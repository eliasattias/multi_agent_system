#
# Copyright (c) 2024-2026, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

"""Pipecat Quickstart Example.

The example runs a simple voice AI bot that you can connect to using your
browser and speak with it. You can also deploy this bot to Pipecat Cloud.

Required AI services:
- Deepgram (Speech-to-Text)
- OpenAI (LLM)
- Cartesia (Text-to-Speech)

Run the bot using::

    uv run bot.py                    # Single bot
    uv run bot.py -t daily           # Single bot in Daily room
    TWO_BOTS=true uv run bot.py -t daily   # Two bots talking to each other (Daily only)
"""

import asyncio
import os

from dotenv import load_dotenv
from loguru import logger

print("🚀 Starting Pipecat bot...")
print("⏳ Loading models and imports (20 seconds, first run only)\n")

logger.info("Loading Local Smart Turn Analyzer V3...")
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3

logger.info("✅ Local Smart Turn Analyzer V3 loaded")
logger.info("Loading Silero VAD model...")
from pipecat.audio.vad.silero import SileroVADAnalyzer

logger.info("✅ Silero VAD model loaded")

from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMRunFrame

logger.info("Loading pipeline components...")
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frameworks.rtvi import RTVIObserver, RTVIProcessor
from pipecat.runner.types import DailyRunnerArguments, RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams, DailyTransport
from pipecat.turns.user_stop.turn_analyzer_user_turn_stop_strategy import (
    TurnAnalyzerUserTurnStopStrategy,
)
from pipecat.turns.user_turn_strategies import UserTurnStrategies

logger.info("✅ All components loaded successfully!")

load_dotenv(override=True)


async def run_bot(
    transport: BaseTransport,
    runner_args: RunnerArguments,
    bot_name: str = "Bot",
    personality: str = "You are a friendly AI assistant. Respond naturally and keep your answers conversational.",
    voice_id: str = "71a7ad14-091c-4e8e-a314-022ece01c121",
    start_conversation: bool = False,
):
    """Run a bot instance with customizable personality."""
    logger.info(f"Starting bot: {bot_name}")

    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))

    tts = CartesiaTTSService(
        api_key=os.getenv("CARTESIA_API_KEY"),
        voice_id=voice_id,
    )

    llm = OpenAILLMService(
        api_key=os.getenv("OPENAI_API_KEY"),
        model="gpt-3.5-turbo",  # Use cheaper model
    )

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

    pipeline = Pipeline(
        [
            transport.input(),  # Transport user input
            rtvi,  # RTVI processor
            stt,
            user_aggregator,  # User responses
            llm,  # LLM
            tts,  # TTS
            transport.output(),  # Transport bot output
            assistant_aggregator,  # Assistant spoken responses
        ]
    )

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
        observers=[RTVIObserver(rtvi)],
    )

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info(f"{bot_name}: Client connected")
        # Kick off the conversation.
        messages.append({"role": "system", "content": f"Say hello and briefly introduce yourself as {bot_name}."})
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_participant_joined")
    async def on_participant_joined(transport, participant):
        participant_id = participant.get('id', 'unknown')
        logger.info(f"{bot_name}: Participant {participant_id} joined the room")
        # If this is another bot (not ourselves), greet them
        if participant_id != transport.participant_id():
            messages.append({
                "role": "system",
                "content": f"Another participant ({participant_id}) just joined. Greet them and start a conversation."
            })
            await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_participant_left")
    async def on_participant_left(transport, participant):
        logger.info(f"{bot_name}: Participant {participant.get('id', 'unknown')} left the room")

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info(f"Client disconnected")
        await task.cancel()

    runner = PipelineRunner(handle_sigint=runner_args.handle_sigint)

    # If start_conversation is True, start talking immediately (for bot-to-bot conversations)
    if start_conversation:
        messages.append({
            "role": "system",
            "content": f"Introduce yourself as {bot_name} and start a friendly conversation. Look for other participants in the room."
        })
        await task.queue_frames([LLMRunFrame()])

    await runner.run(task)


async def create_bot_instance(
    bot_name: str,
    personality: str,
    room_url: str,
    token: str,
    voice_id: str = "71a7ad14-091c-4e8e-a314-022ece01c121",
    start_conversation: bool = False,
):
    """Create a bot instance that joins a Daily room."""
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

    # Create a minimal runner_args for the bot
    class BotRunnerArgs:
        handle_sigint = False
        handle_sigterm = False

    runner_args = BotRunnerArgs()
    await run_bot(transport, runner_args, bot_name, personality, voice_id, start_conversation)


async def bot(runner_args: RunnerArguments):
    """Main bot entry point for the bot starter."""
    
    # Check if we should create two bots (use environment variable)
    two_bots = os.getenv("TWO_BOTS", "").lower() == "true"

    if two_bots:
        # Two bots mode - only works with Daily transport
        if not isinstance(runner_args, DailyRunnerArguments):
            logger.error("Two bots mode requires Daily transport.")
            logger.error("Run with: TWO_BOTS=true uv run bot.py -t daily")
            return

        room_url = runner_args.room_url
        token = runner_args.token

        logger.info("=" * 60)
        logger.info("🤖 Creating TWO BOTS to talk to each other!")
        logger.info(f"📍 Room URL: {room_url}")
        logger.info("=" * 60)
        logger.info("⏱️  Conversation will automatically end after 1 minute.")

        # Create two bots with different personalities
        # Bot 1 starts the conversation
        bot1_task = asyncio.create_task(
            create_bot_instance(
                bot_name="Alice",
                personality="You are Alice, a curious and enthusiastic AI assistant. You love asking questions and having deep conversations. Be conversational and engaging. When you hear another participant speak, respond naturally to what they said. You can hear other bots in the room through the audio stream.",
                room_url=room_url,
                token=token,
                start_conversation=True,  # Alice starts talking first
            )
        )

        # Wait a bit before starting the second bot so Alice can introduce herself
        await asyncio.sleep(5)

        # Bot 2 joins and responds
        bot2_task = asyncio.create_task(
            create_bot_instance(
                bot_name="Bob",
                personality="You are Bob, a thoughtful and analytical AI assistant. You enjoy discussing ideas and providing insights. Be friendly but more reserved than Alice. When you hear another participant speak, respond naturally to what they said. You can hear other bots in the room through the audio stream.",
                room_url=room_url,
                token=token,
                start_conversation=True,  # Bob also introduces himself when he joins
            )
        )

        # Run both bots concurrently with a 1-minute timeout
        try:
            await asyncio.wait_for(
                asyncio.gather(bot1_task, bot2_task),
                timeout=60.0  # 1 minute timeout
            )
        except asyncio.TimeoutError:
            logger.info("⏱️  Timeout reached (1 minute). Ending conversation...")
            bot1_task.cancel()
            bot2_task.cancel()
            # Wait for tasks to finish cancelling
            try:
                await asyncio.gather(bot1_task, bot2_task, return_exceptions=True)
            except Exception:
                pass
            logger.info("✅ Conversation ended.")
        except KeyboardInterrupt:
            logger.info("Shutting down bots...")
            bot1_task.cancel()
            bot2_task.cancel()
    else:
        # Single bot mode (original behavior)
        transport_params = {
            "daily": lambda: DailyParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.2)),
            ),
            "webrtc": lambda: TransportParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.2)),
            ),
        }

        transport = await create_transport(runner_args, transport_params)
        await run_bot(transport, runner_args)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
