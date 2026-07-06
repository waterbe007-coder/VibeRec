from flask import Flask

from viberec import settings
from viberec.web import routes


def create_app():
    settings.ensure_dirs()

    app = Flask(
        __name__,
        template_folder=str(settings.UI_PAGES),
        static_folder=str(settings.UI_ASSETS),
        static_url_path="/assets",
    )

    app.add_url_rule("/", "index", routes.index)
    app.add_url_rule("/signin", "signin", routes.signin)
    app.add_url_rule("/auth/poll", "auth_poll", routes.auth_poll, methods=["GET"])
    app.add_url_rule("/studio", "studio", routes.studio)
    app.add_url_rule("/auth/signout", "auth_signout", routes.auth_signout, methods=["POST"])
    app.add_url_rule(
        "/api/suggest/trending",
        "api_suggest_trending",
        routes.api_suggest_trending,
        methods=["GET"],
    )
    app.add_url_rule(
        "/api/suggest/discover",
        "api_suggest_discover",
        routes.api_suggest_discover,
        methods=["GET"],
    )

    return app
