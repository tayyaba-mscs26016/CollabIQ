"""Demo data: two realistic (but fictional) FYP teams so every screen has something to show.

Accounts (password Demo@12345):
  teacher : sana@demo.collabiq   (supervisor of both teams - grading, official vivas, originality check)
  CropCare AI : tayyaba@demo.collabiq (leader), bilal@, hira@, usman@demo.collabiq
  SmartAttend : zara@demo.collabiq (leader), ahmed@, fatima@demo.collabiq
SmartAttend's report re-uses two CropCare paragraphs, so the originality check has something to find.
Everything is clearly labelled DEMO in the app. Dates are relative to today so the demo never goes stale.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from datetime import date, datetime, timedelta

from . import services as S
from .core.db import insert, one, update
from .core.security import hash_password
from .engine import documents, gitlog, grading, nlp, viva

PASSWORD = "Demo@12345"
TITLE = "CropCare AI - Plant Disease Detection (DEMO)"

PEOPLE = [  # key, name, email, skills, role
    ("tayyaba", "Tayyaba Saeed", "tayyaba@demo.collabiq", ["python", "machine learning", "tensorflow"], "ML lead"),
    ("bilal", "Bilal Ahmed", "bilal@demo.collabiq", ["fastapi", "sql", "python"], "Backend developer"),
    ("hira", "Hira Malik", "hira@demo.collabiq", ["react", "ui design", "report writing"], "Frontend & documentation"),
    ("usman", "Usman Tariq", "usman@demo.collabiq", ["testing"], "Testing"),
]
GIT_IDS = {"tayyaba": ("tayyaba-s", "tayyabasaeed.dev@gmail.com"), "bilal": ("Bilal Ahmed", "bilal.ahmed22@gmail.com"),
           "hira": ("hira.malik", "hiramalik@outlook.com"), "usman": ("UsmanT", "usman.tariq@gmail.com")}

CHAT = [  # (days after start, hour, who, text)
    (1, 20, "tayyaba", "Assalam o alaikum team! FYP idea final: plant disease detection from leaf photos. Sab agree?"),
    (1, 20, "bilal", "Agree, achha idea hai. Main backend API handle kar lunga"),
    (1, 21, "hira", "Main frontend aur report likh lungi"),
    (1, 22, "usman", "haha theek hai 😂 kal baat karte hain"),
    (2, 19, "tayyaba", "Hira tum proposal ka intro aur problem statement kal tak likh do"),
    (2, 19, "hira", "Ok done, kal tak bhej deti hoon"),
    (3, 21, "tayyaba", "Main PlantVillage dataset download kar rahi hoon, 38 classes hain, 54k images"),
    (4, 18, "hira", "Proposal draft upload kar diya hai, please review karo"),
    (5, 20, "bilal", "Database schema bana diya: users, predictions aur feedback tables"),
    (6, 22, "usman", "guys kal match hai dekhna zaroor 🏏"),
    (8, 17, "tayyaba", "Bilal tum FastAPI ka /predict endpoint friday tak bana do"),
    (9, 20, "tayyaba", "Baseline CNN train kiya, accuracy 81% aa rahi hai. Overfitting ho rahi hai"),
    (10, 21, "bilal", "Should we use transfer learning? MobileNetV2 is small enough for mobile"),
    (10, 21, "tayyaba", "Haan, MobileNetV2 with data augmentation try karti hoon"),
    (12, 19, "hira", "Login aur upload page ka UI design Figma par bana liya"),
    (13, 20, "usman", "kya scene hai sab ka? 😅"),
    (14, 18, "bilal", "/predict endpoint working hai, image upload karke top-3 classes return karta hai"),
    (15, 20, "tayyaba", "Usman tum test cases likh do API ke liye next week tak"),
    (16, 21, "usman", "ok"),
    (18, 19, "tayyaba", "MobileNetV2 fine-tuned: validation accuracy 94.2%, F1 0.93. Confusion matrix report mein daalti hoon"),
    (19, 20, "hira", "React upload page connect kar diya API se, result card bhi dikh raha hai"),
    (21, 18, "bilal", "Error: CORS issue aa raha tha frontend se, fix kar diya middleware add karke"),
    (22, 20, "hira", "Main mid presentation ki slides bana rahi hoon"),
    (24, 19, "tayyaba", "Grad-CAM add kiya hai taake model explain kare leaf ka kaunsa hissa dekh raha hai"),
    (26, 21, "bilal", "Prediction history save ho rahi hai SQLite mein, pagination bhi add ki"),
    (28, 20, "usman", "mujhe test cases ka format samajh nahi aaya, koi bata de?"),
    (28, 20, "bilal", "pytest use karo, maine example test likh diya hai tests folder mein"),
    (31, 19, "hira", "Mid evaluation slides final, sab ek dafa dekh lo"),
    (33, 21, "tayyaba", "Mid eval achha gaya! Sir ne kaha class imbalance handle karo"),
    (35, 20, "tayyaba", "Class weights aur focal loss try kiya, minority classes ka recall 0.71 se 0.86 ho gaya"),
    (37, 18, "bilal", "Rate limiting aur input validation add ki API mein, 5MB image limit"),
    (39, 20, "hira", "Report ka literature review complete, 14 papers cite kiye"),
    (41, 21, "usman", "eid ki chuttiyon mein ghar ja raha hoon 🙂"),
    (43, 19, "tayyaba", "Bilal tum model ko TFLite mein convert karke API mein load kar do"),
    (45, 20, "bilal", "TFLite model API mein integrate, response time 120ms se 45ms"),
    (47, 19, "hira", "Dark mode aur Urdu language toggle add kiya frontend mein"),
    (50, 20, "tayyaba", "Field photos par test kiya, accuracy 87% - lab images se kam, limitations section mein likhna hai"),
    (52, 21, "hira", "Hira: methodology aur results chapters report mein add kar diye"),
    (55, 18, "bilal", "Docker file bana di deployment ke liye"),
    (58, 20, "usman", "sorry guys busy tha, ab test cases likhta hoon"),
    (60, 22, "usman", "test_api.py push kar diya 3 tests ke saath"),
    (62, 20, "tayyaba", "Usman please final testing report bhi parson tak likh do"),
    (63, 21, "usman", "ok try karta hoon"),
    (65, 19, "hira", "Final report draft ready hai, sab apne sections check kar lo"),
    (67, 20, "bilal", "API documentation Swagger mein complete"),
    (68, 21, "tayyaba", "Great work team! Final viva ki tayyari shuru karo 💪"),
]

TASKS = [  # title, who, status, due (days after start), done (days after start) or None
    ("Write proposal introduction and problem statement", "hira", "done", 3, 3),
    ("Download and clean PlantVillage dataset", "tayyaba", "done", 5, 4),
    ("Design database schema", "bilal", "done", 6, 5),
    ("Build /predict FastAPI endpoint", "bilal", "done", 12, 14),
    ("Train baseline CNN", "tayyaba", "done", 10, 9),
    ("Fine-tune MobileNetV2 with augmentation", "tayyaba", "done", 20, 18),
    ("Design login and upload UI", "hira", "done", 13, 12),
    ("Connect React upload page to API", "hira", "done", 20, 19),
    ("Write API test cases", "usman", "done", 22, 60),
    ("Mid evaluation slides", "hira", "done", 31, 31),
    ("Add Grad-CAM explanations", "tayyaba", "done", 26, 24),
    ("Handle class imbalance (class weights, focal loss)", "tayyaba", "done", 37, 35),
    ("Convert model to TFLite and load in API", "bilal", "done", 46, 45),
    ("Literature review chapter", "hira", "done", 40, 39),
    ("Docker deployment file", "bilal", "done", 56, 55),
    ("Final testing report", "usman", "todo", 64, None),
    ("Field-photo evaluation and limitations", "tayyaba", "doing", 72, None),
    ("Final report formatting and references", "hira", "doing", 76, None),
    ("User feedback form in app", "usman", "todo", 66, None),
]

DOCS = {  # (uploader, filename) -> sections
    ("tayyaba", "train_model.py"): [("train_model.py", '''import tensorflow as tf
from tensorflow.keras.applications import MobileNetV2

IMG_SIZE = 224
NUM_CLASSES = 38


def build_augmentation():
    """Random flips, rotation and zoom so the model sees varied leaf photos and overfits less."""
    return tf.keras.Sequential([
        tf.keras.layers.RandomFlip("horizontal"),
        tf.keras.layers.RandomRotation(0.15),
        tf.keras.layers.RandomZoom(0.2),
        tf.keras.layers.RandomContrast(0.2),
    ])


def build_model(fine_tune_from=100):
    """Transfer learning: ImageNet MobileNetV2 backbone, frozen up to layer `fine_tune_from`, new softmax head."""
    base = MobileNetV2(input_shape=(IMG_SIZE, IMG_SIZE, 3), include_top=False, weights="imagenet")
    base.trainable = True
    for layer in base.layers[:fine_tune_from]:
        layer.trainable = False
    inputs = tf.keras.Input((IMG_SIZE, IMG_SIZE, 3))
    x = build_augmentation()(inputs)
    x = tf.keras.applications.mobilenet_v2.preprocess_input(x)
    x = base(x, training=False)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(0.3)(x)
    outputs = tf.keras.layers.Dense(NUM_CLASSES, activation="softmax")(x)
    return tf.keras.Model(inputs, outputs)


def focal_loss(gamma=2.0):
    """Focal loss down-weights easy examples so rare disease classes get more attention (class imbalance)."""
    def loss(y_true, y_pred):
        ce = tf.keras.losses.categorical_crossentropy(y_true, y_pred)
        p = tf.reduce_sum(y_true * y_pred, axis=-1)
        return tf.pow(1.0 - p, gamma) * ce
    return loss


def train(train_ds, val_ds, class_weights):
    model = build_model()
    model.compile(optimizer=tf.keras.optimizers.Adam(1e-4), loss=focal_loss(), metrics=["accuracy"])
    early = tf.keras.callbacks.EarlyStopping(patience=4, restore_best_weights=True)
    model.fit(train_ds, validation_data=val_ds, epochs=25, class_weight=class_weights, callbacks=[early])
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    open("cropcare.tflite", "wb").write(converter.convert())
    return model
''')],
    ("bilal", "api.py"): [("api.py", '''from fastapi import FastAPI, File, HTTPException, UploadFile
import numpy as np
import tflite_runtime.interpreter as tflite

app = FastAPI(title="CropCare API")
interpreter = tflite.Interpreter(model_path="cropcare.tflite")
interpreter.allocate_tensors()
MAX_BYTES = 5 * 1024 * 1024


def preprocess(image_bytes):
    """Decode the uploaded leaf photo, resize to 224x224 and scale pixels to [-1, 1] like MobileNetV2 expects."""
    img = decode_and_resize(image_bytes, 224)
    return (np.asarray(img, dtype=np.float32) / 127.5 - 1.0)[None, ...]


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    """Validate the upload, run the TFLite model and return the top-3 diseases with confidence."""
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Image larger than 5 MB")
    if file.content_type not in ("image/jpeg", "image/png"):
        raise HTTPException(415, "Only JPG or PNG images")
    x = preprocess(data)
    interpreter.set_tensor(interpreter.get_input_details()[0]["index"], x)
    interpreter.invoke()
    probs = interpreter.get_tensor(interpreter.get_output_details()[0]["index"])[0]
    top = np.argsort(probs)[::-1][:3]
    save_prediction(file.filename, int(top[0]), float(probs[top[0]]))
    return {"predictions": [{"label": LABELS[i], "confidence": round(float(probs[i]), 3)} for i in top]}


def save_prediction(filename, label, confidence):
    """Store every prediction in SQLite (predictions table) for the history page and later analysis."""
    with db() as con:
        con.execute("INSERT INTO predictions (filename, label, confidence) VALUES (?, ?, ?)", (filename, label, confidence))
''')],
    ("hira", "Final_Report_draft.docx"): [
        ("Final_Report_draft.docx › 1 Introduction",
         "Plant diseases reduce crop yield in Pakistan by an estimated 20 to 40 percent every season. Small farmers "
         "often cannot reach an agriculture expert in time. CropCare AI lets a farmer take a photo of a leaf with a phone "
         "and get the most likely disease, a confidence score and basic treatment advice within seconds. The objectives "
         "are: an accurate image classifier, a fast REST API, a simple bilingual web app, and an honest evaluation on real field photos."),
        ("Final_Report_draft.docx › 3 Methodology",
         "We used the PlantVillage dataset with 54,305 leaf images in 38 classes (healthy and diseased leaves of 14 crops). "
         "Images were split 70/15/15 into training, validation and test sets with stratification so every class appears in each split. "
         "A baseline convolutional neural network reached 81 percent validation accuracy but overfitted. We therefore used transfer "
         "learning with MobileNetV2 pretrained on ImageNet, chosen because it is small and fast enough for mobile devices. "
         "Data augmentation (random flips, rotation, zoom and contrast) reduced overfitting. Because some diseases have far fewer "
         "images, we handled class imbalance with class weights and focal loss, which raised minority-class recall from 0.71 to 0.86. "
         "Grad-CAM heatmaps show which region of the leaf influenced each prediction, so users can trust the result."),
        ("Final_Report_draft.docx › 4 System design",
         "The system has three parts. The model is converted to TensorFlow Lite with default quantisation, reducing the response "
         "time from 120 ms to 45 ms. A FastAPI backend exposes a /predict endpoint that validates the image (JPG or PNG, at most 5 MB), "
         "runs the model and returns the top three classes. Predictions are stored in an SQLite database for the history page. "
         "The React frontend provides upload, results with Grad-CAM, history, dark mode and an Urdu language toggle. "
         "The backend is containerised with Docker for deployment."),
        ("Final_Report_draft.docx › 5 Results",
         "On the held-out test set the fine-tuned MobileNetV2 achieved 94.2 percent accuracy, macro F1 score 0.93, precision 0.94 "
         "and recall 0.92. The confusion matrix shows most errors between early blight and late blight of tomato, which look similar. "
         "On 150 real field photos collected near Multan the accuracy dropped to 87 percent because of complex backgrounds, shadows and "
         "multiple leaves in one photo."),
        ("Final_Report_draft.docx › 6 Limitations and future work",
         "The dataset was captured in a lab with plain backgrounds, so performance falls on field photos (domain shift). Only 14 crops "
         "are covered and important local crops such as cotton are missing. Future work: collect local field data, fine-tune on it, "
         "add cotton and wheat classes, and add an offline Android app using the TFLite model."),
    ],
    ("hira", "Mid_Evaluation_Slides.pptx"): [
        ("Mid_Evaluation_Slides.pptx, slide 2", "Problem: late detection of plant disease. Solution: phone photo -> AI diagnosis in seconds."),
        ("Mid_Evaluation_Slides.pptx, slide 4", "Model: MobileNetV2 transfer learning, data augmentation, 94% validation accuracy. Next: class imbalance, Grad-CAM."),
        ("Mid_Evaluation_Slides.pptx, slide 5", "Architecture: React frontend -> FastAPI /predict -> TFLite model -> SQLite history. Demo of the upload page."),
    ],
    ("usman", "test_api.py"): [("test_api.py", '''from fastapi.testclient import TestClient
from api import app

client = TestClient(app)


def test_predict_rejects_large_file():
    r = client.post("/predict", files={"file": ("big.jpg", b"0" * (6 * 1024 * 1024), "image/jpeg")})
    assert r.status_code == 413


def test_predict_rejects_wrong_type():
    r = client.post("/predict", files={"file": ("a.txt", b"hello", "text/plain")})
    assert r.status_code == 415
''')],
}

# git: per member a list of (day, hour, message, [(path, added, deleted)])
GIT = {
    "tayyaba": [(3, 21, "Add dataset download and split script", [("ml/prepare_data.py", 120, 0)]),
               (9, 20, "Baseline CNN training", [("ml/baseline_cnn.py", 160, 0), ("ml/requirements.txt", 6, 0)]),
               (11, 22, "Add augmentation pipeline", [("ml/train_model.py", 90, 10)]),
               (16, 21, "MobileNetV2 transfer learning", [("ml/train_model.py", 140, 40)]),
               (18, 23, "Fine-tune top layers, early stopping", [("ml/train_model.py", 60, 22), ("ml/notebooks/eval.ipynb", 400, 0)]),
               (20, 20, "Confusion matrix and F1 evaluation", [("ml/evaluate.py", 130, 0)]),
               (24, 19, "Grad-CAM heatmaps", [("ml/gradcam.py", 110, 0)]),
               (27, 21, "Save model checkpoints", [("ml/models/best.h5", 1, 1)]),
               (34, 20, "Class weights for imbalance", [("ml/train_model.py", 45, 12)]),
               (35, 22, "Focal loss", [("ml/train_model.py", 38, 6), ("ml/evaluate.py", 20, 4)]),
               (42, 20, "TFLite export with quantisation", [("ml/train_model.py", 25, 2)]),
               (50, 21, "Field photo evaluation script", [("ml/field_eval.py", 95, 0)]),
               (51, 20, "Fix label order bug in field eval", [("ml/field_eval.py", 8, 5)]),
               (64, 19, "Clean up training code and comments", [("ml/train_model.py", 30, 41)])],
    "bilal": [(5, 20, "Database schema for users and predictions", [("backend/db.py", 85, 0), ("backend/schema.sql", 40, 0)]),
              (13, 21, "FastAPI project setup", [("backend/main.py", 60, 0), ("backend/requirements.txt", 8, 0)]),
              (14, 18, "/predict endpoint with top-3", [("backend/api.py", 120, 10)]),
              (21, 18, "Fix CORS middleware", [("backend/main.py", 12, 2)]),
              (26, 21, "Prediction history with pagination", [("backend/api.py", 70, 8), ("backend/db.py", 20, 3)]),
              (28, 20, "Example pytest test", [("backend/tests/test_example.py", 25, 0)]),
              (37, 18, "Rate limiting and input validation", [("backend/api.py", 55, 12)]),
              (45, 20, "Load TFLite model in API", [("backend/api.py", 48, 30), ("backend/package-lock.json", 5000, 0)]),
              (55, 18, "Dockerfile and compose", [("Dockerfile", 25, 0), ("docker-compose.yml", 20, 0)]),
              (67, 20, "Swagger docs and examples", [("backend/api.py", 40, 5)])],
    "hira": [(12, 19, "Initial React app with routing", [("frontend/src/App.jsx", 90, 0), ("frontend/src/main.jsx", 15, 0)]),
             (19, 20, "Upload page connected to API", [("frontend/src/pages/Upload.jsx", 140, 0), ("frontend/src/api.js", 40, 0)]),
             (20, 21, "Result card with confidence bars", [("frontend/src/components/ResultCard.jsx", 85, 0)]),
             (30, 20, "History page", [("frontend/src/pages/History.jsx", 110, 0)]),
             (47, 19, "Dark mode and Urdu toggle", [("frontend/src/i18n.js", 70, 0), ("frontend/src/App.jsx", 35, 10), ("frontend/src/index.css", 60, 5)]),
             (53, 20, "Grad-CAM view on result page", [("frontend/src/components/HeatmapView.jsx", 75, 0)]),
             (66, 21, "README and screenshots", [("README.md", 60, 5), ("docs/screens.png", 1, 0)])],
    "usman": [(60, 22, "add tests", [("backend/tests/test_api.py", 30, 0)]),
              (66, 23, "update readme", [("README.md", 4, 1)])],
}

WEAK = ["umm the tests check the api, like matlab if it works or not",
        "I think it is for the images, umm, it makes them better", "",
        "I wrote the tests and helped the team, basically"]
OWN_ROLE = {
    "tayyaba": "My part was the whole ML pipeline: data preparation and splitting, MobileNetV2 transfer learning, augmentation, "
              "focal loss for class imbalance, Grad-CAM, evaluation with F1 and the confusion matrix, TFLite export and field testing.",
    "bilal": "My part was the backend: the database schema, the FastAPI predict endpoint, history with pagination, rate limiting "
             "and validation, loading the TFLite model in the API and the Docker deployment.",
    "hira": "My part was the React frontend, the upload and history pages, dark mode and the Urdu toggle, plus the proposal, "
            "literature review and most of the final report.",
}


def _demo_answer(who: str, q: dict, i: int) -> str:
    """A believable spoken answer for the demo: good students explain the reference in their own words."""
    if who == "usman":
        return WEAK[i % len(WEAK)]
    if q.get("topic") == "Own role":
        return OWN_ROLE[who]
    ref = q.get("reference") or ""
    if "def " in ref or "import " in ref:
        docs = re.findall(r'"""(.*?)"""', ref, re.S)
        names = re.findall(r"def (\w+)", ref)
        body = " ".join(d.strip() for d in docs[:2]) or "It prepares the input, runs the model and returns the result."
        return f"So {names[0] if names else 'this function'} is in our code. {body} We needed it because " \
               f"{'the API has to be fast and safe' if who == 'bilal' else 'the model has to generalise to new leaf photos'}."
    sents = [x.strip() for x in re.split(r"(?<=[.!?])\s+", ref) if len(x.split()) > 5]
    pick = " ".join(sents[1:3] if len(sents) > 2 else sents[:2])
    return f"In our project, {pick[0].lower() + pick[1:] if pick else 'we followed the design in the report.'} " \
           f"I worked on this part with the team and tested it myself."



def _dt(start: date, day: int, hour: int, minute: int = 0) -> str:
    return datetime.combine(start + timedelta(days=day), datetime.min.time()).replace(hour=hour % 24, minute=minute).isoformat(timespec="seconds")


def seed(con) -> str:
    done = []
    if not one(con, "SELECT id FROM projects WHERE is_demo = 1 AND title = ?", TITLE):
        done.append(_seed_cropcare(con))
    if not one(con, "SELECT id FROM projects WHERE is_demo = 1 AND title = ?", TITLE2):
        done.append(_seed_smartattend(con))
    seed_meetings(con)
    return "; ".join(done) or "demo projects already present"


def _seed_cropcare(con) -> str:
    rnd = random.Random(7)
    start = date.today() - timedelta(days=70)
    deadline = date.today() + timedelta(days=14)
    ph = hash_password(PASSWORD)

    def user(email, name, role):
        u = one(con, "SELECT id FROM users WHERE email = ?", email)
        if u:
            return u["id"]
        return insert(con, "users", {"email": email, "full_name": name, "role": role, "password_hash": ph,
                                     "created_at": _dt(start, 0, 9), "is_demo": 1})

    teacher = user("sana@demo.collabiq", "Dr. Sana Iqbal", "teacher")
    uids = {k: user(e, n, "student") for k, n, e, *_ in PEOPLE}
    pid = insert(con, "projects", {"title": TITLE, "course": "Final Year Project - BS Data Science",
                                   "description": "Detect plant diseases from a phone photo of a leaf using deep learning "
                                                  "(MobileNetV2 transfer learning), served through a FastAPI backend and a bilingual React web app.",
                                   "member_code": "DEMO42", "teacher_code": "TDEMO7", "created_by": uids["tayyaba"],
                                   "start_date": start.isoformat(), "deadline": deadline.isoformat(),
                                   "settings": {"rubric": grading.DEFAULT_RUBRIC}, "created_at": _dt(start, 0, 10), "is_demo": 1})
    con.execute("INSERT INTO project_teachers (project_id, user_id) VALUES (?, ?)", (pid, teacher))
    mids = {}
    for k, name, email, skills, role in PEOPLE:
        mids[k] = S.add_member(con, pid, name, user_id=uids[k], email=email, leader=(k == "tayyaba"), skills=skills, role_in_team=role)
    members = [{"id": mids[k], "name": n, "aliases": []} for k, n, *_ in PEOPLE]

    # milestones (proposal & mid reviewed, final upcoming)
    ms = {}
    for key, title, day in (("proposal", "Proposal & SRS", 7), ("mid", "Mid evaluation", 32), ("final", "Final report & product", 84)):
        ms[key] = insert(con, "milestones", {"project_id": pid, "title": title, "component_key": key,
                                             "due_date": (start + timedelta(days=day)).isoformat(), "created_at": _dt(start, 0, 10)})

    # chat
    for day, hour, who, text in CHAT:
        sid = mids[who]
        det = nlp.detect_task(text, sid, members, start + timedelta(days=day))
        insert(con, "messages", {"project_id": pid, "member_id": sid, "author_name": dict((k, n) for k, n, *_ in PEOPLE)[who],
                                 "text": text, "created_at": _dt(start, day, hour, rnd.randint(0, 59)),
                                 "classification": nlp.classify_message(text),
                                 "suggestion": det if det.get("is_task") else None,
                                 "suggestion_status": "accepted" if det.get("is_task") else "none"})

    # tasks
    for title, who, status, due, done in TASKS:
        insert(con, "tasks", {"project_id": pid, "title": title, "assignee_id": mids[who], "created_by": mids["tayyaba"],
                              "status": status, "due_date": (start + timedelta(days=due)).isoformat(),
                              "created_at": _dt(start, max(due - 6, 1), 20),
                              "completed_at": _dt(start, done, 21) if done is not None else None,
                              "source": "chat" if who in ("hira", "bilal") and due < 15 else "manual"})

    # git history - written in the real export format and parsed by the real parser
    lines = []
    for who, commits in GIT.items():
        gname, gmail = GIT_IDS[who]
        for i, (day, hour, msg, files) in enumerate(commits):
            h = hashlib.sha1(f"{who}-{i}-{msg}".encode()).hexdigest()
            lines.append(f"@@@{h}|{gname}|{gmail}|{_dt(start, day, hour, rnd.randint(0, 59))}+05:00|{msg}")
            lines += [f"{a}\t{d}\t{p}" for p, a, d in files]
            lines.append("")
    for c in gitlog.parse_git_log("\n".join(lines)):
        con.execute("INSERT OR IGNORE INTO commits (project_id, hash, author, email, date, message, files, effort) VALUES (?,?,?,?,?,?,?,?)",
                    (pid, c["hash"], c["author"], c["email"], c["date"], c["message"], json.dumps(c["files"]),
                     json.dumps(gitlog.commit_effort(c))))

    # documents (text sections are stored directly, so the demo needs no office libraries)
    file_ids = {}
    for (who, fname), sections in DOCS.items():
        secs = [{"source": s, "text": t} for s, t in sections]
        chunks = documents.chunk(secs)
        day = {"train_model.py": 43, "api.py": 46, "Final_Report_draft.docx": 65, "Mid_Evaluation_Slides.pptx": 31, "test_api.py": 60}[fname]
        fid = insert(con, "files", {"project_id": pid, "member_id": mids[who], "filename": fname, "kind": documents.kind_of(fname),
                                    "words": documents.word_count(secs), "size": sum(len(t) for _, t in sections),
                                    "uploaded_at": _dt(start, day, 20), "sections": len(secs),
                                    "purpose": "submission" if fname.startswith("Mid") else "knowledge"})
        con.executemany("INSERT INTO chunks (project_id, file_id, source, text, is_code) VALUES (?,?,?,?,?)",
                        [(pid, fid, c["source"], c["text"], int(c["is_code"])) for c in chunks])
        file_ids[fname] = fid
    # submissions: proposal + mid reviewed by the teacher
    insert(con, "submissions", {"project_id": pid, "milestone_id": ms["proposal"], "file_id": None, "member_id": mids["hira"],
                                "note": "Proposal and SRS (submitted on paper)", "submitted_at": _dt(start, 6, 21), "status": "reviewed",
                                "feedback": "Clear problem statement. Add measurable objectives.", "marks": 8, "reviewed_by": teacher,
                                "reviewed_at": _dt(start, 9, 11)})
    insert(con, "submissions", {"project_id": pid, "milestone_id": ms["mid"], "file_id": file_ids["Mid_Evaluation_Slides.pptx"],
                                "member_id": mids["hira"], "note": "Mid evaluation slides", "submitted_at": _dt(start, 31, 22),
                                "status": "reviewed", "feedback": "Good progress. Handle class imbalance and test on field photos.",
                                "marks": 16, "reviewed_by": teacher, "reviewed_at": _dt(start, 33, 12)})
    con.commit()

    # vivas: official for Bilal, Hira and Usman (taken by the teacher), one practice for Tayyaba
    project = one(con, "SELECT * FROM projects WHERE id = ?", pid)
    analysis = S.compute_analysis(con, project)
    chunks_all = [dict(r) for r in con.execute("SELECT source, text, is_code FROM chunks WHERE project_id = ?", (pid,)).fetchall()]
    for who, mode in (("bilal", "official"), ("hira", "official"), ("usman", "official"), ("tayyaba", "practice")):
        info = next(m for m in analysis["members"] if m["member_id"] == mids[who])
        prefer = [f for (w, f) in DOCS if w == who] + [p for _, _, _, files in GIT[who] for p, *_ in files]
        ctx = viva.retrieve(chunks_all, info["focus_terms"] + [a["area"] for a in info["areas"]], prefer, k=8)
        qs = viva.fallback_questions(info["name"], ctx, info["focus_terms"], info["areas"], 4)
        day = 66 if mode == "official" else 68
        sid = insert(con, "viva_sessions", {"project_id": pid, "member_id": mids[who], "started_by": teacher if mode == "official" else uids[who],
                                            "mode": mode, "language": "en", "num_questions": len(qs), "status": "finished",
                                            "created_at": _dt(start, day, 11), "finished_at": _dt(start, day, 11, 25),
                                            "ai_note": "Demo viva (built-in examiner)."})
        turns = []
        for i, q in enumerate(qs):
            ans = _demo_answer(who, q, i)
            ev = viva.score_answer(q, ans) if ans else {"score": 0.0, "correctness": 0.0, "depth": 0.0, "clarity": 0.0,
                                                         "method": "skipped", "feedback": "Skipped - no answer given.",
                                                         "missing_points": q.get("key_points", [])[:4], "follow_up": None}
            met = viva.speech_metrics(ans, {"input": "voice", "duration_s": max(len(ans.split()) / 2.1, 4),
                                            "pauses": 3 if who == "usman" else 0, "latency_s": 9 if who == "usman" else 2.5})
            t = {"session_id": sid, "idx": i, "question": q["question"], "topic": q.get("topic"), "difficulty": q.get("difficulty"),
                 "reference": q.get("reference", ""), "source": q.get("source", ""), "key_points": q.get("key_points", []),
                 "origin": "builtin", "answer": ans, "metrics": met, "evaluation": ev,
                 "asked_at": _dt(start, day, 11, i * 5), "answered_at": _dt(start, day, 11, i * 5 + 3)}
            insert(con, "viva_turns", t)
            turns.append(t)
        summ = viva.summarize(turns)
        update(con, "viva_sessions", sid, {"summary": summ,
                                           "teacher_comment": {"bilal": "Confident and specific about his backend work.",
                                                               "hira": "Explains both the UI and the model choices well.",
                                                               "usman": "Could not explain his own tests. Discuss contribution with the team."}.get(who)})
    S.save_settings(con, project, {"team_marks": {"proposal": 8, "mid": 16}})
    S.invalidate(con, pid)
    con.commit()
    return f"created demo project '{TITLE}' (team code DEMO42, teacher code TDEMO7, password {PASSWORD})"


# ---------------------------------------------------------------------------------------------- team 2
TITLE2 = "SmartAttend - Face Recognition Attendance (DEMO)"
PEOPLE2 = [
    ("zara", "Zara Hussain", "zara@demo.collabiq", ["python", "computer vision", "opencv"], "Team leader & ML"),
    ("ahmed", "Ahmed Raza", "ahmed@demo.collabiq", ["fastapi", "sql"], "Backend"),
    ("fatima", "Fatima Noor", "fatima@demo.collabiq", ["react", "report writing"], "Frontend & report"),
]
GIT_IDS2 = {"zara": ("zara-h", "zarahussain@gmail.com"), "ahmed": ("Ahmed Raza", "ahmedraza.dev@gmail.com"),
            "fatima": ("fatima-noor", "fatimanoor@outlook.com")}
CHAT2 = [
    (1, 20, "zara", "Assalam o alaikum team, SmartAttend ka scope final karte hain: face detection + recognition + attendance sheet"),
    (1, 21, "ahmed", "main backend aur database dekh lunga"),
    (2, 19, "fatima", "main UI aur report likh lungi"),
    (3, 20, "zara", "Ahmed tum student table ka schema friday tak bana do"),
    (9, 21, "ahmed", "Schema done, students aur attendance tables ready"),
    (15, 20, "zara", "Face embeddings ke liye FaceNet try kiya, accuracy achi aa rahi hai"),
    (22, 21, "fatima", "Fatima ne dashboard ka first version push kar diya"),
    (30, 19, "zara", "Mid presentation kal hai, sab apni slides bhej do"),
    (38, 20, "ahmed", "Mark attendance API complete, 120 ms mein response"),
    (47, 21, "fatima", "Report ka methodology aur system design section likh diya"),
    (55, 20, "zara", "Lighting test ke liye class mein photos le aate hain"),
    (56, 21, "ahmed", "Excel export mein date filter add kar raha hoon"),
    (57, 19, "fatima", "Report ke figures update kar diye, references kal tak"),
]
TASKS2 = [  # title, who, status, due, done
    ("Project proposal", "zara", "done", 5, 4), ("Student and attendance database schema", "ahmed", "done", 8, 7),
    ("Face detection with MTCNN", "zara", "done", 14, 13), ("Admin dashboard UI", "fatima", "done", 22, 21),
    ("FaceNet embeddings and matching", "zara", "done", 26, 24), ("Mark-attendance API", "ahmed", "done", 38, 37),
    ("Report methodology and design", "fatima", "done", 47, 46), ("Export attendance to Excel", "ahmed", "done", 52, 50),
    ("Lighting and pose evaluation", "zara", "doing", 66, None), ("Final report and references", "fatima", "todo", 75, None),
]
GIT2 = {
    "zara": [(12, 22, "MTCNN face detection", [("ml/detect.py", 140, 10)]), (24, 23, "FaceNet embeddings", [("ml/embed.py", 180, 20)]),
             (40, 21, "Threshold tuning", [("ml/match.py", 60, 15)]), (56, 22, "Lighting test script", [("ml/eval.py", 90, 5)])],
    "ahmed": [(7, 20, "DB schema", [("api/models.py", 110, 0)]), (36, 22, "Attendance API", [("api/main.py", 160, 12)]),
              (50, 21, "Excel export", [("api/export.py", 85, 4)]),
              (56, 22, "Date filter on export", [("api/export.py", 40, 6)])],
    "fatima": [(20, 21, "Dashboard UI", [("web/src/App.jsx", 210, 15)]), (44, 20, "Charts on dashboard", [("web/src/Stats.jsx", 95, 8)]),
               (57, 20, "Report figures on dashboard", [("web/src/Stats.jsx", 30, 4)])],
}
DOCS2 = {("fatima", "SmartAttend_Report.docx"): [
    ("SmartAttend_Report.docx › 1 Introduction",
     "Taking attendance by calling names wastes up to ten minutes of every lecture and proxy attendance is common. "
     "SmartAttend recognises students from a single classroom photo and marks attendance automatically. The teacher "
     "takes one photo at the start of the class, the system detects every face, matches it with the enrolled students "
     "and fills the attendance sheet, which can be exported to Excel."),
    ("SmartAttend_Report.docx › 3 Methodology",
     "Faces are detected with MTCNN and aligned before recognition. We therefore used transfer learning with MobileNetV2 "
     "pretrained on ImageNet, chosen because it is small and fast enough for mobile devices. Data augmentation (random flips, "
     "rotation, zoom and contrast) reduced overfitting. Because some students have far fewer images, we handled class "
     "imbalance with class weights and focal loss, which raised minority-class recall. Each face is turned into a "
     "128-dimensional FaceNet embedding and matched with cosine distance."),
    ("SmartAttend_Report.docx › 4 System design",
     "The system has three parts. The model is converted to TensorFlow Lite with default quantisation, reducing the "
     "response time from 120 ms to 45 ms. A FastAPI backend exposes a /predict endpoint that validates the image (JPG or "
     "PNG, at most 5 MB), runs the model and returns the top three classes. Predictions are stored in an SQLite database "
     "for the history page. The React frontend shows the attendance sheet and statistics for each course."),
    ("SmartAttend_Report.docx › 5 Results",
     "On 40 classroom photos with 1,150 faces the system reached 96.1 percent recognition accuracy in good light and 88 "
     "percent in dim light. False matches happened mostly between students wearing masks. Marking a full class takes "
     "about four seconds on a laptop CPU."),
]}


def _seed_smartattend(con) -> str:
    rnd = random.Random(11)
    start = date.today() - timedelta(days=58)
    deadline = date.today() + timedelta(days=26)
    ph = hash_password(PASSWORD)

    def user(email, name, role):
        u = one(con, "SELECT id FROM users WHERE email = ?", email)
        return u["id"] if u else insert(con, "users", {"email": email, "full_name": name, "role": role, "password_hash": ph,
                                                        "created_at": _dt(start, 0, 9), "is_demo": 1})

    teacher = user("sana@demo.collabiq", "Dr. Sana Iqbal", "teacher")
    uids = {k: user(e, n, "student") for k, n, e, *_ in PEOPLE2}
    pid = insert(con, "projects", {"title": TITLE2, "course": "Final Year Project - BS Computer Science",
                                   "description": "Mark class attendance from one classroom photo using face detection (MTCNN) and "
                                                  "face recognition (FaceNet embeddings), with a FastAPI backend and a React dashboard.",
                                   "member_code": "DEMO77", "teacher_code": "TDEMO8", "created_by": uids["zara"],
                                   "start_date": start.isoformat(), "deadline": deadline.isoformat(),
                                   "settings": {"rubric": grading.DEFAULT_RUBRIC}, "created_at": _dt(start, 0, 10), "is_demo": 1})
    con.execute("INSERT INTO project_teachers (project_id, user_id) VALUES (?, ?)", (pid, teacher))
    mids = {k: S.add_member(con, pid, n, user_id=uids[k], email=e, leader=(k == "zara"), skills=sk, role_in_team=r)
            for k, n, e, sk, r in PEOPLE2}
    members = [{"id": mids[k], "name": n, "aliases": []} for k, n, *_ in PEOPLE2]
    names = {k: n for k, n, *_ in PEOPLE2}
    for key, title, day in (("proposal", "Proposal & SRS", 6), ("mid", "Mid evaluation", 31), ("final", "Final report & product", 84)):
        insert(con, "milestones", {"project_id": pid, "title": title, "component_key": key,
                                   "due_date": (start + timedelta(days=day)).isoformat(), "created_at": _dt(start, 0, 10)})
    for day, hour, who, text in CHAT2:
        det = nlp.detect_task(text, mids[who], members, start + timedelta(days=day))
        insert(con, "messages", {"project_id": pid, "member_id": mids[who], "author_name": names[who], "text": text,
                                 "created_at": _dt(start, day, hour, rnd.randint(0, 59)), "classification": nlp.classify_message(text),
                                 "suggestion": det if det.get("is_task") else None,
                                 "suggestion_status": "accepted" if det.get("is_task") else "none"})
    for title, who, status, due, done in TASKS2:
        insert(con, "tasks", {"project_id": pid, "title": title, "assignee_id": mids[who], "created_by": mids["zara"],
                              "status": status, "due_date": (start + timedelta(days=due)).isoformat(),
                              "created_at": _dt(start, max(due - 8, 1), 20),
                              "completed_at": _dt(start, done, 21) if done is not None else None, "source": "manual"})
    lines = []
    for who, commits in GIT2.items():
        gname, gmail = GIT_IDS2[who]
        for i, (day, hour, msg, files) in enumerate(commits):
            h = hashlib.sha1(f"sa-{who}-{i}-{msg}".encode()).hexdigest()
            lines.append(f"@@@{h}|{gname}|{gmail}|{_dt(start, day, hour, rnd.randint(0, 59))}+05:00|{msg}")
            lines += [f"{a}\t{d}\t{p}" for p, a, d in files]
            lines.append("")
    for c in gitlog.parse_git_log("\n".join(lines)):
        con.execute("INSERT OR IGNORE INTO commits (project_id, hash, author, email, date, message, files, effort) VALUES (?,?,?,?,?,?,?,?)",
                    (pid, c["hash"], c["author"], c["email"], c["date"], c["message"], json.dumps(c["files"]),
                     json.dumps(gitlog.commit_effort(c))))
    for (who, fname), sections in DOCS2.items():
        secs = [{"source": a, "text": b} for a, b in sections]
        fid = insert(con, "files", {"project_id": pid, "member_id": mids[who], "filename": fname, "kind": documents.kind_of(fname),
                                    "words": documents.word_count(secs), "size": sum(len(b) for _, b in sections),
                                    "uploaded_at": _dt(start, 55, 20), "sections": len(secs), "purpose": "knowledge"})
        con.executemany("INSERT INTO chunks (project_id, file_id, source, text, is_code) VALUES (?,?,?,?,?)",
                        [(pid, fid, c["source"], c["text"], int(c["is_code"])) for c in documents.chunk(secs)])
    S.invalidate(con, pid)
    con.commit()
    return f"created demo project '{TITLE2}' (team code DEMO77, teacher code TDEMO8)"


# ------------------------------------------------------------------ demo meetings (also added to older demo databases)
MEETINGS = {
    TITLE: [  # day, hour, title, attendees, notes
        (3, 17, "Kick-off meeting", ["tayyaba", "bilal", "hira", "usman"],
         "Scope final kiya: leaf photo se 10 diseases detect karni hain.\n"
         "We decided to use MobileNetV2 transfer learning because the laptop GPUs are weak.\n"
         "Bilal tum FastAPI backend ka skeleton friday tak bana do.\n"
         "Hira tum proposal ka draft parson tak likh do.\n"
         "Usman dataset ki cleaning kar lena next week tak.\n"
         "Dataset ka masla hai: PlantVillage images lab background par hain, field photos kam hain."),
        (17, 18, "Model review", ["tayyaba", "bilal", "hira"],
         "Tayyaba ne first model dikhaya, validation accuracy 91% aa rahi hai.\n"
         "Agreed to add data augmentation (rotation, brightness) before training again.\n"
         "Bilal tum /predict endpoint 15 tareekh tak complete kar do.\n"
         "Usman meeting mein nahi aaya, dataset cleaning abhi pending hai.\n"
         "Hira tum frontend ka upload page bana do this week."),
        (31, 16, "Mid evaluation prep", ["tayyaba", "bilal", "hira", "usman"],
         "Mid presentation ki slides final kar di, Hira present karegi.\n"
         "Decided that the demo will run on the laptop, not on the cloud, to avoid internet problems.\n"
         "Usman tum unit tests likh do API ke liye friday tak.\n"
         "Model ka size 14 MB hai, TensorFlow Lite convert karna hai - Tayyaba dekh legi."),
        (45, 18, "Integration meeting", ["tayyaba", "bilal", "hira"],
         "Frontend aur backend connect ho gaye, upload se result 45 ms mein aa raha hai.\n"
         "Grad-CAM heatmap result page par dikhana tay hua.\n"
         "Bilal tum Docker file bana do deployment ke liye next week tak.\n"
         "Usman ka testing wala kaam late hai, unit tests abhi tak nahi aaye.\n"
         "Risk: field photos par accuracy 78% tak gir jati hai."),
        (63, 17, "Final report planning", ["tayyaba", "bilal", "hira"],
         "Final report ke chapters divide kiye: methodology Tayyaba, system design Bilal, testing Usman, introduction Hira.\n"
         "Agreed that every chapter must be in the shared doc by the 15th.\n"
         "Hira tum final report ka formatting aur references 11 tareekh tak kar do.\n"
         "Usman tum final testing report parson tak likh do.\n"
         "Tayyaba field-photo evaluation aur limitations wala section likh legi.\n"
         "Concern: Usman do meetings se nahi aaya aur testing ka kaam pending hai."),
        (71, 17, "Viva rehearsal", [], "Agenda: har member apna module 5 minute mein explain karega; supervisor ke possible sawal practice karenge."),
    ],
    TITLE2: [
        (2, 18, "Kick-off meeting", ["zara", "ahmed", "fatima"],
         "SmartAttend ka scope final: face detection, recognition aur attendance sheet.\n"
         "We decided to use MTCNN for detection and FaceNet embeddings for matching.\n"
         "Ahmed tum student table ka schema friday tak bana do.\n"
         "Fatima tum admin dashboard ka design next week tak bana do."),
        (20, 17, "Progress check", ["zara", "ahmed", "fatima"],
         "Face detection kaam kar raha hai, recognition par kaam chal raha hai.\n"
         "Agreed to keep a matching threshold of 0.7 after testing.\n"
         "Ahmed tum mark-attendance API next week tak complete kar do.\n"
         "Masla: kam roshni mein faces detect nahi ho rahe."),
        (40, 18, "Report planning", ["zara", "fatima"],
         "Report ke sections divide kiye: methodology aur design Fatima, results Zara.\n"
         "Ahmed tum Excel export bana do next week tak.\n"
         "Decided to test with 30 students in one class."),
        (54, 17, "Testing meeting", ["zara", "ahmed", "fatima"],
         "Lighting test ke liye class mein photos lene ka plan bana.\n"
         "Zara tum lighting aur pose evaluation 12 tareekh tak complete kar do.\n"
         "Fatima tum final report ke references likh do next week tak.\n"
         "Risk: final report abhi adhoori hai."),
        (60, 16, "Supervisor update", [], "Agenda: demo dikhana aur final report ka outline supervisor se approve karwana."),
    ],
}


def seed_meetings(con) -> None:
    from .engine import minutes as MIN
    for title, plan in MEETINGS.items():
        p = one(con, "SELECT * FROM projects WHERE is_demo = 1 AND title = ?", title)
        if not p or one(con, "SELECT id FROM meetings WHERE project_id = ?", p["id"]):
            continue
        start = date.fromisoformat(p["start_date"])
        members = S.members_of(con, p["id"])
        by_first = {m["name"].split()[0].lower(): m["id"] for m in members}
        for i, (day, hour, mtitle, who, notes) in enumerate(plan):
            held = start + timedelta(days=day)
            att = [by_first[w] for w in who if w in by_first]
            past = held <= date.today()
            mins = None
            if past:
                mins = MIN.build(notes, members, held, len(att))
                for a in mins["action_items"]:
                    a["status"] = "added" if i < len(plan) - 2 else "open"
            insert(con, "meetings", {"project_id": p["id"], "title": mtitle, "held_at": f"{held.isoformat()}T{hour:02d}:00",
                                     "duration_min": 45, "agenda": "" if past else notes, "notes": notes if past else "",
                                     "attendees": att if past else [], "minutes": mins,
                                     "minutes_at": f"{held.isoformat()}T{hour + 1:02d}:00:00" if mins else None,
                                     "created_by": p["created_by"], "created_at": f"{held.isoformat()}T{hour:02d}:00:00"})
    con.commit()
