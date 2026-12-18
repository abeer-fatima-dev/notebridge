import os
import sys

# Ensure we're in the project root
os.chdir(r"c:\Users\IT LAND\notebridge")
sys.path.insert(0, r"c:\Users\IT LAND\notebridge")

from alembic.config import Config
config = Config('c:\\Users\\IT LAND\\notebridge\\alembic.ini')
print('script_location:', config.get_alembic_option('script_location'))
print('Config file:', config.config_file_name)

# Also test Flask-Migrate's get_config
from flask_migrate import Migrate
migrate = Migrate()
cfg2 = migrate.get_config()
print('Flask-Migrate config_file:', cfg2.config_file_name)
print('Flask-Migrate script_location:', cfg2.get_alembic_option('script_location'))