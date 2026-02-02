#
# Copyright (c) 2024-2026, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

"""
Two Bots Talking Example

This script creates two AI bots that can talk to each other in a Daily room.
Both bots join the same room and have a conversation.
    
Run with:
    uv run two-bots-talking.py -t daily

Then open http://localhost:7860 in your browser to see both bots in the room.
"""

import asyncio
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import EndFrame, LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
    UserTurnStoppedMessage,
    AssistantTurnStoppedMessage,
)
from pipecat.observers.loggers.user_bot_latency_log_observer import UserBotLatencyLogObserver
from pipecat.processors.frameworks.rtvi import RTVIObserver, RTVIProcessor
from pipecat.runner.types import DailyRunnerArguments, RunnerArguments
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.daily.transport import DailyParams, DailyTransport
from pipecat.turns.user_stop.turn_analyzer_user_turn_stop_strategy import (
    TurnAnalyzerUserTurnStopStrategy,
)
from pipecat.turns.user_turn_strategies import UserTurnStrategies

load_dotenv(override=True)

# Set up logging to file
log_dir = Path("logs")
log_dir.mkdir(exist_ok=True)
log_file = log_dir / f"conversation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logger.add(log_file, rotation="10 MB", level="INFO")
logger.info(f"📝 Logging to: {log_file}")

# Transcript storage
transcript_file = log_dir / f"transcript_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

# Latency metrics storage
latency_file = log_dir / f"latency_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
latency_data = []


async def create_bot(
    bot_name: str,
    personality: str,
    room_url: str,
    token: str,
    voice_id: str = "71a7ad14-091c-4e8e-a314-022ece01c121",
):
    """Create a bot instance that joins a Daily room."""
    logger.info(f"Creating bot: {bot_name}")
    logger.info(f"  → Joining room: {room_url}")

    # Create Daily transport
    transport = DailyTransport(
        room_url,
        token,
        bot_name,
        params=DailyParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.2)),
        ),
    )

    # Initialize services
    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))
    tts = CartesiaTTSService(
        api_key=os.getenv("CARTESIA_API_KEY"),
        voice_id=voice_id,
        allow_interruptions=False,
    )
    llm = OpenAILLMService(
        api_key=os.getenv("OPENAI_API_KEY"),
        model="gpt-3.5-turbo",
    )

    # Set up conversation context
    messages = [
        {
            "role": "system",
            "content": personality,
        },
    ]

    context = LLMContext(messages)
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            user_turn_strategies=UserTurnStrategies(
                stop=[TurnAnalyzerUserTurnStopStrategy(turn_analyzer=LocalSmartTurnAnalyzerV3())]
            ),
        ),
    )

    rtvi = RTVIProcessor()
    
    # Latency tracking
    latency_observer = UserBotLatencyLogObserver()
    bot_response_start_time = None

    # Create pipeline
    pipeline = Pipeline(
        [
            transport.input(),
            rtvi,
            stt,
            user_aggregator,
            llm,
            tts,
            transport.output(),
            assistant_aggregator,
        ]
    )

    # Define closing phrases
    closing_phrases = [
        "have a great day",
        "have a nice day",
        "have a wonderful day",
        "have a good day",
        "goodbye",
        "bye",
        "see you later",
        "talk to you later",
        "until next time",
        "take care",
        "farewell",
    ]
    
    # Track transcripts and latency using event handlers
    @user_aggregator.event_handler("on_user_turn_stopped")
    async def on_user_turn_stopped(aggregator, strategy, message: UserTurnStoppedMessage):
        """Capture what the bot heard (user speech)."""
        nonlocal bot_response_start_time
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] USER (heard by {bot_name}): {message.content}"
        logger.info(f"🎤 {line}")
        # Save to file immediately
        with open(transcript_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        
        # Record when user turn stopped - this starts the latency timer
        bot_response_start_time = datetime.now()
        logger.info(f"⏱️  {bot_name}: User turn stopped, starting response processing...")
        
        # Check if the other bot said a closing phrase - if so, respond and leave
        message_lower = message.content.lower()
        if any(phrase in message_lower for phrase in closing_phrases):
            logger.info(f"👋 {bot_name} heard closing phrase - will respond and leave...")
            # Add a closing response to the messages
            messages.append({
                "role": "system",
                "content": "The other participant is saying goodbye. Respond with a brief, friendly closing (like 'you too, have a great day' or 'goodbye') and then end the conversation.",
            })
            await task.queue_frames([LLMRunFrame()])
#this endpoint is triggered when the bot stops talking
    @assistant_aggregator.event_handler("on_assistant_turn_stopped")
    async def on_assistant_turn_stopped(aggregator, message: AssistantTurnStoppedMessage):
        """Capture what the bot said."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {bot_name}: {message.content}"
        logger.info(f"🤖 {line}")
        # Save to file immediately
        with open(transcript_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        
        # Calculate latency metrics
        nonlocal bot_response_start_time
        if bot_response_start_time:
            response_latency = (datetime.now() - bot_response_start_time).total_seconds()
            latency_entry = {
                "bot": bot_name,
                "timestamp": timestamp,
                "response_latency_seconds": response_latency,
                "message_length": len(message.content),
            }
            latency_data.append(latency_entry)
            
            logger.info(f"⏱️  {bot_name}: Response latency: {response_latency:.2f}s")
            
            # Save latency to file
            with open(latency_file, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {bot_name}: Response latency = {response_latency:.2f}s\n")
        
        # Check if this is a closing phrase - if so, leave the call
        message_lower = message.content.lower()
        if any(phrase in message_lower for phrase in closing_phrases):
            logger.info(f"👋 {bot_name} said closing phrase - leaving the call in 3 seconds...")
            # Wait a moment for the message to finish speaking
            await asyncio.sleep(3)
            # Signal end of session and cancel the task
            try:
                await task.queue_frames([EndFrame()])
                logger.info(f"✅ {bot_name} sent EndFrame - leaving the room")
            except Exception as e:
                logger.error(f"Error sending EndFrame: {e}")
            # Cancel the task to clean up
            try:
                await task.cancel()
                logger.info(f"✅ {bot_name} task cancelled")
            except Exception as e:
                logger.error(f"Error cancelling task: {e}")

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
        observers=[
            RTVIObserver(rtvi),
            latency_observer,  # Built-in latency observer (logs to console)
        ],
    )

    # Event handlers
    #this endpoint is triggered when a participant joins the room
    @transport.event_handler("on_participant_joined")
    async def on_participant_joined(transport, participant):
        participant_id = participant.get('id', 'unknown')
        logger.info(f"👥 {bot_name}: Participant {participant_id} joined the room")

#this endpoint is triggered when a participant leaves the room
    @transport.event_handler("on_participant_left")
    async def on_participant_left(transport, participant):
        participant_id = participant.get('id', 'unknown')
        logger.info(f"👋 {bot_name}: Participant {participant_id} left the room")

    # Start the bot
    runner = PipelineRunner()

    # Introduce the bot
    messages.append(
        {
            "role": "system",
            "content": f"Introduce yourself as {bot_name}. Keep it brief and friendly.",
        }
    )
    await task.queue_frames([LLMRunFrame()])

    logger.info(f"{bot_name} joining room: {room_url}")
    await runner.run(task)


async def bot(runner_args: RunnerArguments):
    """Main bot entry point - creates two bots in the same room."""
    if not isinstance(runner_args, DailyRunnerArguments):
        logger.error("This example requires Daily transport. Run with: -t daily")
        logger.error("Example: uv run two-bots-talking.py -t daily")
        return

    room_url = runner_args.room_url
    token = runner_args.token

    logger.info("=" * 60)
    logger.info("🤖 Creating TWO BOTS to talk to each other!")
    logger.info(f"📍 Room URL: {room_url}")
    logger.info(f"📝 Transcript will be saved to: {transcript_file}")
    logger.info(f"📋 Full logs will be saved to: {log_file}")
    logger.info(f"⏱️  Latency metrics will be saved to: {latency_file}")
    logger.info("=" * 60)
    logger.info("Both bots will join the same room and can hear each other.")
    logger.info("They will start a conversation when they detect each other speaking.")
    logger.info("💬 Conversation will run until you stop it (Ctrl+C).")
    logger.info("")
    logger.info(f"🤖 Bot 1 (John) will join: {room_url}")
    logger.info(f"🤖 Bot 2 (Bob) will join: {room_url}")
    logger.info("✅ Both bots using the same room URL")
    logger.info("")

    # Initialize transcript file
    with open(transcript_file, "w", encoding="utf-8") as f:
        f.write(f"Conversation Transcript\n")
        f.write(f"Room: {room_url}\n")
        f.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("=" * 60 + "\n\n")
    
    # Initialize latency file
    with open(latency_file, "w", encoding="utf-8") as f:
        f.write(f"Latency Metrics\n")
        f.write(f"Room: {room_url}\n")
        f.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("=" * 60 + "\n")
        f.write("Format: [timestamp] Bot: Response latency = X.XXs\n")
        f.write("=" * 60 + "\n\n")

    # Create two bots with different personalities
    bot1_task = asyncio.create_task(
        create_bot(
            bot_name="John",
            personality="You are John, a curious and enthusiastic AI assistant as a banker. You have three questions you must answer a client. If you don't know the answer feel free to get creative but be succinct. Be conversational and engaging. When you hear another participant speak, respond naturally to what they said.",
            room_url=room_url,
            token=token,
            voice_id="a167e0f3-df7e-4d52-a9c3-f949145efdab",
        )
    )

    # Wait a bit before starting the second bot
    await asyncio.sleep(3)

    bot2_task = asyncio.create_task(
        create_bot(
            bot_name="Bob",
            personality="You are Bob, a thoughtful and analytical AI assistant. You have 3 questions to ask your banker John about your bank account. Be friendly but more reserved than John. When you hear another participant speak, respond naturally to what they said.",
            room_url=room_url,
            token=token,
            voice_id="5ee9feff-1265-424a-9d7f-8e4d431a12c7",
        )
    )

    # Run both bots concurrently (no timeout - runs until stopped)
    try:
        await asyncio.gather(bot1_task, bot2_task)
    except KeyboardInterrupt:
        logger.info("")
        logger.info("🛑 Shutting down bots...")
        bot1_task.cancel()
        bot2_task.cancel()
        # Wait for tasks to finish cancelling
        try:
            await asyncio.gather(bot1_task, bot2_task, return_exceptions=True)
        except Exception:
            pass

        # Finalize transcript
        with open(transcript_file, "a", encoding="utf-8") as f:
            f.write("\n" + "=" * 60 + "\n")
            f.write(f"Ended: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # Calculate and save latency statistics
        if latency_data:
            avg_latency = sum(d["response_latency_seconds"] for d in latency_data) / len(latency_data)
            min_latency = min(d["response_latency_seconds"] for d in latency_data)
            max_latency = max(d["response_latency_seconds"] for d in latency_data)
            
            with open(latency_file, "a", encoding="utf-8") as f:
                f.write("\n" + "=" * 60 + "\n")
                f.write("Latency Statistics\n")
                f.write("=" * 60 + "\n")
                f.write(f"Total responses: {len(latency_data)}\n")
                f.write(f"Average latency: {avg_latency:.2f}s\n")
                f.write(f"Min latency: {min_latency:.2f}s\n")
                f.write(f"Max latency: {max_latency:.2f}s\n")
                f.write(f"Ended: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            
            logger.info("")
            logger.info("⏱️  Latency Statistics:")
            logger.info(f"   Total responses: {len(latency_data)}")
            logger.info(f"   Average latency: {avg_latency:.2f}s")
            logger.info(f"   Min latency: {min_latency:.2f}s")
            logger.info(f"   Max latency: {max_latency:.2f}s")
        
        logger.info("✅ Conversation ended.")
        logger.info(f"📝 Transcript saved to: {transcript_file}")
        logger.info(f"⏱️  Latency metrics saved to: {latency_file}")
        logger.info(f"📋 Full logs saved to: {log_file}")


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
