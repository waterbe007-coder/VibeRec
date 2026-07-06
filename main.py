import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from viberec import create_app
from viberec import settings

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host=settings.APP_HOST, port=settings.APP_PORT)
