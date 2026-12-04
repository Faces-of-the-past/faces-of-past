import os.path
from pathlib import Path

import cv2
from insightface.app import FaceAnalysis
from insightface.utils.face_align import norm_crop2, trans_points2d

from detection.conf import PAINTINGS_DIR, DETECTION_DIR, FACES_DIR

APP = FaceAnalysis()
APP.prepare()


def detect_face(file_name: str) -> None:
    img_path = os.path.join(PAINTINGS_DIR, file_name)
    image = cv2.imread(img_path)
    faces = APP.get(image)
    detection_path = os.path.join(DETECTION_DIR, file_name)
    cv2.imwrite(detection_path, APP.draw_on(image, faces))
    return faces


def detect_many_faces(show_crop=True):
    CROP_SIZE = 224  # must be a multiple of 112 (or 128)

    app = FaceAnalysis(allowed_modules=["detection"])
    app.prepare(ctx_id=0, det_thresh=0.8, det_size=(1024, 1024))

    source_path = Path(PAINTINGS_DIR)
    crop_path = FACES_DIR
    detection_path = DETECTION_DIR
    # crop_path.mkdir(exist_ok=True)

    # if show_crop:
    #     detection_path.mkdir(exist_ok=True)
    painting_files = sorted(source_path.glob("*.jp*g"))
    for painting_file in painting_files:
        img = cv2.imread(str(painting_file))
        if img is None:
            print(f"Could not read {painting_file}")
            continue
        faces = detect_face(str(painting_file))

    for i, face in enumerate(faces):
        if face.kps is None:
            continue
        face_crop, M = norm_crop2(img, landmark=face.kps, image_size=CROP_SIZE)
        img_crop_path = os.path.join(crop_path, f"{painting_file.stem}-{i}.jpg")
        cv2.imwrite(img_crop_path, face_crop)

        if show_crop:
            crop_vis = face_crop.copy()
            kps_crop = trans_points2d(face.kps, M)
            for j, (x, y) in enumerate(kps_crop.astype(int)):
                color = (0, 255, 0) if j in (0, 3) else (0, 0, 255)
                cv2.circle(crop_vis, (int(x), int(y)), 1, color, 2)
            img_detection_path = os.path.join(DETECTION_DIR, f"{painting_file.stem}-{i}-crop.jpg")
            cv2.imwrite(img_detection_path, crop_vis)


if __name__ == '__main__':
    # painting_file_name = '0000005601'
    # detect_face(painting_file_name)
    detect_many_faces(True)
