# 3D Dragon Gesture Controller

A full-screen, one-page web application that tracks your hand via webcam and controls a 3D dragon with real-time gestures, fire breath, sparks, lighting reflection, and dynamic corner vignette.

## Project Structure

```text
cv/
├── README.md
├── .gitignore
├── assets/                     Original files (never modify)
│   ├── blend/                  All four .blend files
│   ├── textures/               Original .jpg and .png files
│   └── readme.txt
├── frontend/                   React, Vite, Three.js, React Three Fiber, drei, postprocessing, GSAP
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── public/
│   │   ├── models/             dragon.glb (exported via Blender)
│   │   └── textures/           Web-ready dragon textures and fire sprites
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── styles.css
│       ├── components/         CameraView, DragonScene, Dragon, FireBreath, Sparks, LightReflection, Vignette, InfoButton, InstructionPanel, ErrorMessage
│       ├── hooks/              useCamera, useGestureSocket, useDragonAnimation
│       ├── shaders/            glow.vert, glow.frag
│       └── utils/              coordinates.js
└── backend/                    Python, FastAPI, OpenCV, MediaPipe Tasks Hand Landmarker
    ├── requirements.txt
    ├── run.py
    ├── models/                 hand_landmarker.task
    ├── scripts/                download_model.py, export_dragon.py
    ├── app/
    │   ├── main.py
    │   ├── api/                health.py, tracking_ws.py
    │   ├── core/               config.py, logging.py
    │   ├── vision/             frame_decoder.py, hand_tracker.py, openness.py, gestures.py, smoothing.py
    │   └── schemas/            tracking.py
    └── tests/                  test_gestures.py, test_openness.py, test_websocket.py
```

## Gesture Controls

| Gesture | Behavior |
| --- | --- |
| Open hand | Calm idle (`Idel_New`) with a soft glow at the mouth |
| Closing hand / Fist | Fire grows steadily, strongest at a full fist, with stronger glow and vignette |
| Victory (two fingers) | Walk (`Walk_New`), never triggers closing-hand fire |
| Index finger only | Run (`Run_New`), never triggers closing-hand fire |
| Thumbs up | Fly (`Fly_New`), never triggers closing-hand fire |
| No hand visible | Returns to idle (`Idel_New`) and fire fades out |

The dragon follows your hand smoothly, crossfades between baked animations, and requires gestures to stay stable for multiple consecutive frames before transitioning.

## Prerequisites

- **Python 3.10+** (tested with Python 3.12)
- **Node.js 18+** (tested with Node 22)
- **Blender 3.6 LTS or 4.x** (required to export `Dragon_Baked_Actions.blend` to `dragon.glb`)
- A working webcam

## Step 1: Export the Dragon Model from Blender

`assets/blend/Dragon_Baked_Actions.blend` is a Blender 2.79 file containing:
- Mesh: `Dragon_Mesh`
- Rig: `Armature`
- Actions: `Idel_New` (original spelling preserved), `Walk_New`, `Run_New`, `Fly_New`

If Blender is not installed on Windows:

```powershell
winget install BlenderFoundation.Blender
```

Then run the included export script from `cv/`:

```powershell
blender --background assets/blend/Dragon_Baked_Actions.blend --python backend/scripts/export_dragon.py -- --texture-set auto --render-preview
```

What `export_dragon.py` does:
1. Checks UVs and material image slots on `Dragon_Mesh` to pick the matching texture pair (`Dragon_ground_color.jpg` + `Dragon_Nor.jpg` or `Dragon_Bump_Col2.jpg` + `Dragon_Nor_mirror2.jpg`). You can override with `--texture-set ground` or `--texture-set bump`.
2. Rebuilds legacy Blender 2.79 materials with `Principled BSDF` (compatible with Blender 3.x and 4.x) using the compressed web-ready textures in `frontend/public/textures/`.
3. Excludes all floor meshes and floor textures.
4. Pushes `Idel_New`, `Walk_New`, `Run_New`, and `Fly_New` onto NLA tracks with exact names.
5. Exports `frontend/public/models/dragon.glb` and saves a preview image to `backend/dragon_export_preview.png`.

Verify `backend/dragon_export_preview.png` before running the app.

## Step 2: Backend Setup

From `cv/backend/`:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/download_model.py
```

Run tests:

```powershell
python -m pytest -v
```

Start the FastAPI tracking server (listens on `http://localhost:8000`, WebSocket at `ws://localhost:8000/ws/track`):

```powershell
python run.py
```

## Step 3: Frontend Setup

From `cv/frontend/`:

```powershell
npm install
npm run dev
```

Open `http://localhost:5173` in your browser and allow webcam access.

For a production build:

```powershell
npm run build
npm run preview
```

## Environment Variables (Optional)

Backend (`DRAGON_` prefix):
- `DRAGON_PORT` (default `8000`)
- `DRAGON_GESTURE_STABILITY_FRAMES` (default `4`)
- `DRAGON_POSITION_SMOOTHING_ALPHA` (default `0.28`)
- `DRAGON_OPENNESS_SMOOTHING_ALPHA` (default `0.30`)

Frontend:
- `VITE_WS_URL` (optional; defaults to same-origin `/ws/track` proxied by Vite)

## Credits

Dragon 3D model, armature rig, and textures by **3DHaupt.com** (see `assets/readme.txt`).
