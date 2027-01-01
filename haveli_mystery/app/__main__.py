"""Start the game in the browser:  python -m app  and open http://127.0.0.1:8010"""

import uvicorn

from app.main import create_app

if __name__ == "__main__":
    # 127.0.0.1: only this computer can open it, which matters in vulnerable mode
    uvicorn.run(create_app(), host="127.0.0.1", port=8010)
