import os.path

import cv2
from insightface.app import FaceAnalysis

from detection.conf import PAINTINGS_DIR, DETECTION_DIR

app = FaceAnalysis()
app.prepare()
painting_file_name = '0000005601'
img_path = os.path.join(PAINTINGS_DIR, painting_file_name + '.jpg')
image = cv2.imread(img_path)
faces = app.get(image)
detection_path = os.path.join(DETECTION_DIR, painting_file_name + '.jpg')
cv2.imwrite(detection_path, app.draw_on(image, faces))
