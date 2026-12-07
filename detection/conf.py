import os

from decouple import config

SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SOURCE_DIR)
BASE_DATA_DIR = os.path.join(PROJECT_ROOT, 'data')

PAINTINGS_DIR = os.path.join(PROJECT_ROOT, 'data', 'paintings')
DETECTION_DIR = os.path.join(PROJECT_ROOT, 'data', 'detection')
FACES_DIR = os.path.join(PROJECT_ROOT, 'data', 'faces')
MANIFESTS_DIR = os.path.join(PROJECT_ROOT, 'data', 'manifests')

LOGGING_LEVEL = config('LOGGING_LEVEL', default='DEBUG')
