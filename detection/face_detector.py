import csv
import os.path
from pathlib import Path

import cv2
from insightface.app import FaceAnalysis
from insightface.app.common import Face
from insightface.utils.face_align import norm_crop2

from detection import logger
from detection.conf import PAINTINGS_DIR, DETECTION_DIR, FACES_DIR, LOGGING_LEVEL, MANIFESTS_DIR

APP = FaceAnalysis()
APP.prepare()

logger = logger.setup_logging('detector', LOGGING_LEVEL)
MANIFEST_FIELDS = ['file_name', 'file_path']
NO_FACES_PAINTINGS = []
MULTIPLE_FACES_PAINTINGS = []


def detect_face(file_name: str) -> list[Face]:
    img_path = os.path.join(PAINTINGS_DIR, file_name)
    image = cv2.imread(img_path)
    faces = APP.get(image)
    row = {'file_name': file_name, 'file_path': img_path}
    if len(faces) != 0:
        detection_path = os.path.join(DETECTION_DIR, file_name)
        cv2.imwrite(detection_path, APP.draw_on(image, faces))
        logger.debug(f'Creating annotated faces of image: {file_name}')
    elif len(faces) == 0:
        NO_FACES_PAINTINGS.append(row)
    if len(faces) > 1:
        MULTIPLE_FACES_PAINTINGS.append(row)
    return faces


def detect_many_faces() -> None:
    CROP_SIZE = 224  # must be a multiple of 112 (or 128)

    app = FaceAnalysis(allowed_modules=["detection"])
    app.prepare(ctx_id=0, det_thresh=0.8, det_size=(1024, 1024))

    source_path = Path(PAINTINGS_DIR)
    crop_path = FACES_DIR
    painting_files = sorted(source_path.glob("*.jp*g"))
    for painting_file in painting_files:
        img = cv2.imread(str(painting_file))
        if img is None:
            print(f"Could not read {painting_file}")
            continue
        faces = detect_face(painting_file.name)

        for i, face in enumerate(faces):
            if face.kps is None:
                continue
            face_crop, M = norm_crop2(img, landmark=face.kps, image_size=CROP_SIZE)
            img_crop_path = os.path.join(crop_path, f"{painting_file.stem}-{i}.jpg")
            cv2.imwrite(img_crop_path, face_crop)


def write_no_faces_manifest():
    manifest_no_faces_file_path = os.path.join(MANIFESTS_DIR, 'no_faces_manifest.csv')
    manifest_multiple_faces_file_path = os.path.join(MANIFESTS_DIR, 'multiple_faces_manifest.csv')

    with open(manifest_no_faces_file_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(NO_FACES_PAINTINGS)

    with open(manifest_multiple_faces_file_path, "w", newline="", encoding="utf-8") as fm:
        writer = csv.DictWriter(fm, fieldnames=MANIFEST_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(MULTIPLE_FACES_PAINTINGS)


if __name__ == '__main__':
    detect_many_faces()
    write_no_faces_manifest()
