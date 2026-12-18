import os
os.chdir(r'c:\Users\IT LAND\notebridge')
from app import create_app, db
from app.models import User

app = create_app()
with app.app_context():
    user = User.query.filter_by(email='abeerfatima.tech@gmail.com').first()
    print(f'User: {user.id} - {user.email}')
    print(f'Check password: {user.check_password("password123")}')