import io

import face_recognition
from PIL import Image

from face_search import prepare_image


def encode_image_bytes(data):
    image = prepare_image(Image.open(io.BytesIO(data)))
    locations = face_recognition.face_locations(image)
    return face_recognition.face_encodings(image, known_face_locations=locations)