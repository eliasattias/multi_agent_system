#!/usr/bin/env python3
"""
Simple metrics server for displaying bot conversation metrics.
Run with: uv run metrics_server.py
Then open http://localhost:8080 in your browser.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

try:
    from flask import Flask, jsonify, render_template_string
    from flask_cors import CORS
except ImportError as e:
    print("ERROR: Flask is not installed!")
    print("Please install dependencies:")
    print("  uv pip install flask flask-cors")
    print("  OR")
    print("  pip3 install flask flask-cors")
    sys.exit(1)

app = Flask(__name__)
CORS(app)

# Error handler
@app.errorhandler(500)
def internal_error(error):
    import traceback
    return f"<h1>500 Internal Server Error</h1><pre>{traceback.format_exc()}</pre>", 500

# Directory where logs are stored
LOG_DIR = Path("logs")

# HTML Template for the dashboard (defined early so routes can use it)
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Bot Conversation Metrics</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        
        header {
            background: white;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 30px;
            text-align: center;
        }
        
        h1 {
            color: #333;
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        
        .subtitle {
            color: #666;
            font-size: 1.1em;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        
        .stat-card {
            background: white;
            padding: 25px;
            border-radius: 15px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            text-align: center;
        }
        
        .stat-card h3 {
            color: #666;
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 10px;
        }
        
        .stat-card .value {
            font-size: 2.5em;
            font-weight: bold;
            color: #667eea;
        }
        
        .stat-card .unit {
            font-size: 0.6em;
            color: #999;
        }
        
        .charts-container {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(500px, 1fr));
            gap: 30px;
            margin-bottom: 30px;
        }
        
        .chart-card {
            background: white;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
        }
        
        .chart-card h2 {
            color: #333;
            margin-bottom: 20px;
            font-size: 1.5em;
        }
        
        .transcript-container {
            background: white;
            padding: 30px;
            border-radius: 15px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            max-height: 600px;
            overflow-y: auto;
        }
        
        .transcript-container h2 {
            color: #333;
            margin-bottom: 20px;
            font-size: 1.5em;
        }
        
        .message {
            padding: 15px;
            margin-bottom: 15px;
            border-radius: 10px;
            border-left: 4px solid #667eea;
        }
        
        .message.bot {
            background: #f0f4ff;
            border-left-color: #667eea;
        }
        
        .message.user {
            background: #fff4f0;
            border-left-color: #ff6b6b;
        }
        
        .message-header {
            font-weight: bold;
            color: #333;
            margin-bottom: 5px;
        }
        
        .message-time {
            color: #999;
            font-size: 0.85em;
        }
        
        .message-content {
            color: #555;
            margin-top: 8px;
            line-height: 1.5;
        }
        
        .refresh-btn {
            background: #667eea;
            color: white;
            border: none;
            padding: 12px 30px;
            border-radius: 8px;
            font-size: 1em;
            cursor: pointer;
            margin-top: 20px;
            transition: background 0.3s;
        }
        
        .refresh-btn:hover {
            background: #5568d3;
        }
        
        .loading {
            text-align: center;
            color: white;
            font-size: 1.2em;
            padding: 40px;
        }
        
        .no-data {
            text-align: center;
            color: #999;
            padding: 40px;
            font-size: 1.1em;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🤖 Bot Conversation Metrics</h1>
            <p class="subtitle">Real-time metrics and transcripts from bot conversations</p>
        </header>
        
        <div id="loading" class="loading">Loading metrics...</div>
        
        <div id="content" style="display: none;">
            <div class="stats-grid" id="stats-grid"></div>
            
            <div class="charts-container">
                <div class="chart-card">
                    <h2>Response Latency Over Time</h2>
                    <canvas id="latencyChart"></canvas>
                </div>
                
                <div class="chart-card">
                    <h2>Latency Distribution by Bot</h2>
                    <canvas id="botLatencyChart"></canvas>
                </div>
            </div>
            
            <div class="transcript-container">
                <h2>Conversation Transcript</h2>
                <div id="transcript"></div>
            </div>
            
            <div style="text-align: center;">
                <button class="refresh-btn" onclick="loadMetrics()">🔄 Refresh Metrics</button>
            </div>
        </div>
    </div>
    
    <script>
        let latencyChart = null;
        let botLatencyChart = null;
        
        async function loadMetrics() {
            try {
                const response = await fetch('/api/metrics');
                const data = await response.json();
                
                document.getElementById('loading').style.display = 'none';
                document.getElementById('content').style.display = 'block';
                
                if (!data.latency_metrics || data.latency_metrics.length === 0) {
                    document.getElementById('content').innerHTML = '<div class="no-data">No metrics available yet. Run a bot conversation first!</div>';
                    return;
                }
                
                displayStats(data.statistics, data.bot_statistics);
                displayLatencyChart(data.latency_metrics);
                displayBotLatencyChart(data.bot_statistics);
                displayTranscript(data.messages);
            } catch (error) {
                console.error('Error loading metrics:', error);
                document.getElementById('loading').innerHTML = '<div class="no-data">Error loading metrics. Make sure the server is running.</div>';
            }
        }
        
        function displayStats(stats, botStats) {
            const statsGrid = document.getElementById('stats-grid');
            statsGrid.innerHTML = '';
            
            if (stats.total_responses) {
                statsGrid.innerHTML += `
                    <div class="stat-card">
                        <h3>Total Responses</h3>
                        <div class="value">${stats.total_responses}</div>
                    </div>
                    <div class="stat-card">
                        <h3>Average Latency</h3>
                        <div class="value">${stats.average_latency.toFixed(2)}<span class="unit">s</span></div>
                    </div>
                    <div class="stat-card">
                        <h3>Min Latency</h3>
                        <div class="value">${stats.min_latency.toFixed(2)}<span class="unit">s</span></div>
                    </div>
                    <div class="stat-card">
                        <h3>Max Latency</h3>
                        <div class="value">${stats.max_latency.toFixed(2)}<span class="unit">s</span></div>
                    </div>
                `;
            }
            
            // Add bot-specific stats
            for (const [bot, botStat] of Object.entries(botStats)) {
                statsGrid.innerHTML += `
                    <div class="stat-card">
                        <h3>${bot} - Avg Latency</h3>
                        <div class="value">${botStat.average.toFixed(2)}<span class="unit">s</span></div>
                    </div>
                `;
            }
        }
        
        function displayLatencyChart(metrics) {
            const ctx = document.getElementById('latencyChart').getContext('2d');
            
            const labels = metrics.map((m, i) => `Response ${i + 1}`);
            const latencies = metrics.map(m => m.latency);
            const bots = metrics.map(m => m.bot);
            
            const datasets = {};
            bots.forEach((bot, i) => {
                if (!datasets[bot]) {
                    datasets[bot] = {
                        label: bot,
                        data: [],
                        borderColor: bot === 'John' ? '#667eea' : '#f093fb',
                        backgroundColor: bot === 'John' ? 'rgba(102, 126, 234, 0.1)' : 'rgba(240, 147, 251, 0.1)',
                        tension: 0.4
                    };
                }
                datasets[bot].data.push(latencies[i]);
            });
            
            if (latencyChart) {
                latencyChart.destroy();
            }
            
            latencyChart = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: labels,
                    datasets: Object.values(datasets)
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            position: 'top',
                        },
                        title: {
                            display: false
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: 'Latency (seconds)'
                            }
                        }
                    }
                }
            });
        }
        
        function displayBotLatencyChart(botStats) {
            const ctx = document.getElementById('botLatencyChart').getContext('2d');
            
            const bots = Object.keys(botStats);
            const averages = bots.map(bot => botStats[bot].average);
            const mins = bots.map(bot => botStats[bot].min);
            const maxs = bots.map(bot => botStats[bot].max);
            
            if (botLatencyChart) {
                botLatencyChart.destroy();
            }
            
            botLatencyChart = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: bots,
                    datasets: [
                        {
                            label: 'Average',
                            data: averages,
                            backgroundColor: '#667eea'
                        },
                        {
                            label: 'Min',
                            data: mins,
                            backgroundColor: '#48bb78'
                        },
                        {
                            label: 'Max',
                            data: maxs,
                            backgroundColor: '#f56565'
                        }
                    ]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            position: 'top',
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: 'Latency (seconds)'
                            }
                        }
                    }
                }
            });
        }
        
        function displayTranscript(messages) {
            const transcriptDiv = document.getElementById('transcript');
            
            if (!messages || messages.length === 0) {
                transcriptDiv.innerHTML = '<div class="no-data">No transcript available</div>';
                return;
            }
            
            transcriptDiv.innerHTML = messages.map(msg => `
                <div class="message ${msg.speaker}">
                    <div class="message-header">
                        ${msg.speaker === 'bot' ? '🤖' : '🎤'} ${msg.bot}
                        <span class="message-time">[${msg.timestamp}]</span>
                    </div>
                    <div class="message-content">${msg.message}</div>
                </div>
            `).join('');
            
            // Scroll to bottom
            transcriptDiv.scrollTop = transcriptDiv.scrollHeight;
        }
        
        // Load metrics on page load
        loadMetrics();
        
        // Auto-refresh every 5 seconds
        setInterval(loadMetrics, 5000);
    </script>
</body>
</html>
"""


def parse_latency_file(latency_file: Path):
    """Parse latency file and extract metrics from two-bots-talking.py format.
    
    Expected format: [timestamp] Bot: Response latency = X.XXs
    Example: [17:39:28] John: Response latency = 2.34s
    """
    if not latency_file.exists():
        return []
    
    metrics = []
    with open(latency_file, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            # Skip header lines and empty lines
            if not line or line.startswith("Latency Metrics") or line.startswith("Room:") or line.startswith("Started:") or line.startswith("Ended:") or line.startswith("Format:") or line.startswith("="):
                continue
            
            if "Response latency =" in line:
                # Parse: [timestamp] Bot: Response latency = X.XXs
                try:
                    # Split on ": Response latency =" to separate bot name and latency value
                    parts = line.split(": Response latency =")
                    if len(parts) == 2:
                        # parts[0] = "[timestamp] Bot"
                        left_part = parts[0].strip()
                        # Extract timestamp and bot name
                        if "]" in left_part:
                            timestamp_part = left_part.split("]")[0].replace("[", "").strip()
                            bot_name = left_part.split("]")[1].strip() if len(left_part.split("]")) > 1 else "Unknown"
                        else:
                            timestamp_part = ""
                            bot_name = left_part
                        
                        # Extract latency value (remove 's' suffix)
                        latency_str = parts[1].strip().replace("s", "").strip()
                        latency = float(latency_str)
                        
                        metrics.append({
                            "timestamp": timestamp_part,
                            "bot": bot_name,
                            "latency": latency
                        })
                except Exception as e:
                    print(f"Warning: Error parsing latency line {line_num}: {line}")
                    print(f"  Error: {e}")
    
    return metrics


def parse_transcript_file(transcript_file: Path):
    """Parse transcript file and extract conversation from two-bots-talking.py format.
    
    Expected formats:
    - Bot message: [timestamp] Bot: message
    - User message: [timestamp] USER (heard by Bot): message
    """
    if not transcript_file.exists():
        return []
    
    messages = []
    with open(transcript_file, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            # Skip header lines and empty lines
            if not line or line.startswith("=") or line.startswith("Conversation") or line.startswith("Room:") or line.startswith("Started:") or line.startswith("Ended:"):
                continue
            
            # Parse: [timestamp] Bot: message or [timestamp] USER (heard by Bot): message
            if "]" in line and ":" in line:
                try:
                    # Extract timestamp
                    timestamp_part = line.split("]")[0].replace("[", "").strip()
                    content = line.split("]", 1)[1].strip()
                    
                    if "USER (heard by" in content:
                        # User message format: USER (heard by Bot): message
                        try:
                            # Extract bot name and message
                            bot_part = content.split("heard by")[1].split("):")[0].strip()
                            message = content.split("):", 1)[1].strip() if "):" in content else content.split("):")[0]
                            messages.append({
                                "timestamp": timestamp_part,
                                "speaker": "user",
                                "bot": bot_part,
                                "message": message
                            })
                        except Exception as e:
                            print(f"Warning: Error parsing user message line {line_num}: {line}")
                            print(f"  Error: {e}")
                    else:
                        # Bot message format: Bot: message
                        parts = content.split(":", 1)
                        if len(parts) == 2:
                            bot_name = parts[0].strip()
                            message = parts[1].strip()
                            messages.append({
                                "timestamp": timestamp_part,
                                "speaker": "bot",
                                "bot": bot_name,
                                "message": message
                            })
                        else:
                            print(f"Warning: Unexpected bot message format line {line_num}: {line}")
                except Exception as e:
                    print(f"Warning: Error parsing transcript line {line_num}: {line}")
                    print(f"  Error: {e}")
    
    return messages


def get_latest_files():
    """Get the most recent latency and transcript files."""
    if not LOG_DIR.exists():
        return None, None
    
    latency_files = sorted(LOG_DIR.glob("latency_*.txt"), reverse=True)
    transcript_files = sorted(LOG_DIR.glob("transcript_*.txt"), reverse=True)
    
    latest_latency = latency_files[0] if latency_files else None
    latest_transcript = transcript_files[0] if transcript_files else None
    
    return latest_latency, latest_transcript


@app.route("/test")
def test():
    """Test endpoint to verify server is working."""
    return jsonify({"status": "ok", "message": "Server is running!"})


@app.route("/api/debug")
def debug():
    """Debug endpoint to see what files are being read."""
    latency_file, transcript_file = get_latest_files()
    
    latency_exists = latency_file.exists() if latency_file else False
    transcript_exists = transcript_file.exists() if transcript_file else False
    
    latency_preview = []
    transcript_preview = []
    
    if latency_file and latency_exists:
        with open(latency_file, "r", encoding="utf-8") as f:
            latency_preview = [line.strip() for line in f.readlines()[:5]]
    
    if transcript_file and transcript_exists:
        with open(transcript_file, "r", encoding="utf-8") as f:
            transcript_preview = [line.strip() for line in f.readlines()[:5]]
    
    return jsonify({
        "log_dir": str(LOG_DIR),
        "log_dir_exists": LOG_DIR.exists(),
        "latency_file": str(latency_file) if latency_file else None,
        "latency_exists": latency_exists,
        "latency_preview": latency_preview,
        "transcript_file": str(transcript_file) if transcript_file else None,
        "transcript_exists": transcript_exists,
        "transcript_preview": transcript_preview,
        "all_latency_files": [str(f) for f in sorted(LOG_DIR.glob("latency_*.txt"), reverse=True)[:5]] if LOG_DIR.exists() else [],
        "all_transcript_files": [str(f) for f in sorted(LOG_DIR.glob("transcript_*.txt"), reverse=True)[:5]] if LOG_DIR.exists() else [],
    })


@app.route("/")
def index():
    """Serve the main HTML page."""
    try:
        return render_template_string(HTML_TEMPLATE)
    except Exception as e:
        import traceback
        error_msg = f"<h1>Error rendering template</h1><pre>{str(e)}\n\n{traceback.format_exc()}</pre>"
        return error_msg, 500


@app.route("/api/metrics")
def get_metrics():
    """Get metrics from the latest call."""
    try:
        latency_file, transcript_file = get_latest_files()
        
        latency_metrics = parse_latency_file(latency_file) if latency_file else []
        messages = parse_transcript_file(transcript_file) if transcript_file else []
        
        # Calculate statistics
        latencies = [m["latency"] for m in latency_metrics]
        stats = {}
        if latencies:
            stats = {
                "total_responses": len(latencies),
                "average_latency": sum(latencies) / len(latencies),
                "min_latency": min(latencies),
                "max_latency": max(latencies),
            }
        
        # Group metrics by bot
        bot_metrics = {}
        for metric in latency_metrics:
            bot = metric["bot"]
            if bot not in bot_metrics:
                bot_metrics[bot] = []
            bot_metrics[bot].append(metric["latency"])
        
        bot_stats = {}
        for bot, latencies_list in bot_metrics.items():
            bot_stats[bot] = {
                "count": len(latencies_list),
                "average": sum(latencies_list) / len(latencies_list),
                "min": min(latencies_list),
                "max": max(latencies_list),
            }
        
        return jsonify({
            "latency_metrics": latency_metrics,
            "messages": messages,
            "statistics": stats,
            "bot_statistics": bot_stats,
            "latency_file": str(latency_file) if latency_file else None,
            "transcript_file": str(transcript_file) if transcript_file else None,
        })
    except Exception as e:
        import traceback
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@app.route("/api/calls")
def get_calls():
    """Get list of all calls."""
    if not LOG_DIR.exists():
        return jsonify({"calls": []})
    
    calls = []
    transcript_files = sorted(LOG_DIR.glob("transcript_*.txt"), reverse=True)
    
    for transcript_file in transcript_files:
        # Extract timestamp from filename: transcript_YYYYMMDD_HHMMSS.txt
        try:
            timestamp_str = transcript_file.stem.replace("transcript_", "")
            dt = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
            calls.append({
                "id": transcript_file.stem,
                "timestamp": dt.isoformat(),
                "transcript_file": str(transcript_file),
                "latency_file": str(transcript_file.parent / f"latency_{timestamp_str}.txt"),
            })
        except Exception as e:
            print(f"Error parsing filename: {transcript_file}, {e}")
    
    return jsonify({"calls": calls})


if __name__ == "__main__":
    print("🚀 Starting metrics server...")
    print("📊 Open http://localhost:8080 in your browser")
    print("=" * 60)
    
    # Ensure logs directory exists
    LOG_DIR.mkdir(exist_ok=True)
    
    try:
        app.run(host="0.0.0.0", port=8080, debug=True)
    except Exception as e:
        print(f"Error starting server: {e}")
        import traceback
        traceback.print_exc()
