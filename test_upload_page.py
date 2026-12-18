import os
os.chdir(r'c:\Users\IT LAND\notebridge')
from app import create_app
from app.models import Subject

app = create_app()
with app.app_context():
    # Simulate what the upload route does
    from flask import request
    from flask_login import current_user
    from app import db

    # We need to simulate a logged-in user context
    # Let's just test the Subject.query
    subjects = Subject.query.filter_by(user_id=1).all()
    print(f'Subjects for user 1: {len(subjects)}')
    for s in subjects:
        print(f'  Subject {s.id}: {s.name}')

    # Try to render the template
    from flask import render_template
    try:
        result = render_template('documents/upload.html', subjects=subjects, preselected_subject_id=None)
        print('Template rendered successfully')
    except Exception as e:
        import traceback
        print(f'Template error: {e}')
        traceback.print_exc()