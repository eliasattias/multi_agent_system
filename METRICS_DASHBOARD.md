# Metrics Dashboard

A simple web-based dashboard for viewing bot conversation metrics and transcripts in real-time.

## Features

- 📊 **Real-time Metrics**: View latency statistics, response times, and bot performance
- 📈 **Interactive Charts**: Visualize latency trends over time and compare bot performance
- 💬 **Conversation Transcripts**: See full conversation logs with timestamps
- 🔄 **Auto-refresh**: Automatically updates every 5 seconds

## Quick Start

1. **Start the metrics server:**
   ```bash
   uv run metrics_server.py
   ```
   
   Or use the convenience script:
   ```bash
   ./start_metrics_server.sh
   ```

2. **Open your browser:**
   Navigate to `http://localhost:8080`

3. **Run your bot conversation:**
   ```bash
   uv run two-bots-talking.py -t daily
   ```

4. **View metrics:**
   The dashboard will automatically show metrics from the latest conversation.

## What's Displayed

### Statistics Cards
- **Total Responses**: Number of bot responses in the conversation
- **Average Latency**: Mean response time across all bots
- **Min/Max Latency**: Fastest and slowest response times
- **Per-Bot Averages**: Individual bot performance metrics

### Charts
- **Response Latency Over Time**: Line chart showing latency for each response
- **Latency Distribution by Bot**: Bar chart comparing average, min, and max latency per bot

### Transcript
- Full conversation log with:
  - Timestamps
  - Speaker identification (Bot or User)
  - Message content
  - Color-coded by speaker type

## API Endpoints

The server provides REST API endpoints:

- `GET /` - Main dashboard page
- `GET /api/metrics` - Get metrics from latest call
- `GET /api/calls` - Get list of all calls

## How It Works

1. The `two-bots-talking.py` script writes metrics to `logs/latency_*.txt` and `logs/transcript_*.txt`
2. The metrics server reads these files and parses the data
3. The frontend fetches data via the API and displays it with charts
4. Auto-refresh keeps the dashboard up-to-date

## Customization

You can customize the dashboard by editing `metrics_server.py`:
- Change the port (default: 8080)
- Modify chart colors and styles
- Add additional metrics
- Customize the HTML template

## Troubleshooting

**No metrics showing?**
- Make sure you've run at least one bot conversation
- Check that `logs/` directory exists and contains files
- Verify the server is running on port 8080

**Charts not displaying?**
- Check browser console for errors
- Ensure you have internet connection (Chart.js is loaded from CDN)
- Try refreshing the page

**Server won't start?**
- Make sure Flask is installed: `uv pip install flask flask-cors`
- Check if port 8080 is already in use
- Verify Python 3.10+ is installed
