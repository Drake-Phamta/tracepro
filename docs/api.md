# API Reference

## Base URL
`http://localhost:8000`

## WebSocket
`ws://localhost:8000/ws` — Real-time inspection results push

Connect to receive JSON messages with `type: "inspection_result"` containing full `InspectionRecord` data.

---

## Endpoints

### Health Check
`GET /api/health`

Returns: `{"status": "ok", "service": "trace-pro", "version": "1.1.0"}`

---

### Inspection

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/inspect` | Upload one image for inspection |
| `POST` | `/api/batch` | Upload multiple images |

---

### Results

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/results?limit=100&offset=0&search=` | List results (paginated) |
| `GET` | `/api/results/stats?shift_id=` | Aggregate stats from SQLite |
| `GET` | `/api/results/ng?limit=100` | List NG results only |
| `GET` | `/api/results/{sample_id}` | Get single result by ID |
| `GET` | `/api/results/{sample_id}/image` | Serve artifact image |
| `DELETE` | `/api/results/{sample_id}` | Delete a result |
| `DELETE` | `/api/results/ng` | Clear all NG results |

---

### Shift Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/shift/start` | Start a new shift (body: `{operator, batch_id, notes}`) |
| `POST` | `/api/shift/end` | End current shift (body: `{notes}`) |
| `GET` | `/api/shift/current` | Get current active shift with live stats |
| `GET` | `/api/shift/history?limit=20` | List past shifts with summaries |

---

### Camera

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/camera/status` | Camera connection status |
| `POST` | `/api/camera/connect` | Connect to camera device |
| `POST` | `/api/camera/disconnect` | Disconnect camera |
| `GET` | `/api/camera/frame` | Get current MJPEG frame |
| `GET` | `/api/camera/stream` | MJPEG video stream |
| `POST` | `/api/camera/autoscan/start` | Start auto-scan mode |
| `POST` | `/api/camera/autoscan/stop` | Stop auto-scan mode |
| `GET` | `/api/camera/devices` | List available camera devices |

---

### Configuration

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/config/profiles` | List customer profiles |
| `POST` | `/api/config/profiles/{id}/activate` | Set active profile |
| `GET` | `/api/config/active` | Get current active config |
| `POST` | `/api/config/decoder` | Switch decoder backend |

---

### Adaptation

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/adaptation/calibrate` | Run calibration on a dataset |
| `GET` | `/api/adaptation/experiments` | List past experiments |

---

### Export

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/mes/export` | Export results to mock MES |
| `GET` | `/api/export/csv` | Download results as CSV |

---

### Benchmark

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/benchmark/summary` | Get latest benchmark summary |
| `POST` | `/api/benchmark/run` | Trigger a benchmark run |

---

## Static Files
- `/` — Web UI (demo dashboard)
- `/static/css/styles.css` — Stylesheet
- `/static/js/app.js` — Frontend logic
