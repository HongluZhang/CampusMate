import os
from flask import Flask
from .db import init_app, init_db, seed_demo_data
def create_app(test_config=None):
 app=Flask(__name__,instance_relative_config=True)
 app.config.from_object("config.Config")
 if test_config: app.config.update(test_config)
 os.makedirs(app.instance_path,exist_ok=True)
 init_app(app)
 from .routes import main_bp,api_bp
 from .social import social_bp
 app.register_blueprint(main_bp)
 app.register_blueprint(api_bp,url_prefix="/api")
 app.register_blueprint(social_bp,url_prefix="/api")
 with app.app_context():
  init_db()
  seed_demo_data()
 return app
