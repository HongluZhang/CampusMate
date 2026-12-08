import os
BASE_DIR=os.path.abspath(os.path.dirname(__file__))
class Config:
 SECRET_KEY=os.environ.get('SECRET_KEY','change-this-secret')
 DATABASE=os.path.join(BASE_DIR,'instance','campusmate.sqlite3')
 AVATAR_FOLDER=os.path.join(BASE_DIR,'instance','avatars')
 MAX_AVATAR_BYTES=2*1024*1024
