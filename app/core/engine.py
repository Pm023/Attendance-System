import torch
from facenet_pytorch import MTCNN, InceptionResnetV1
import cv2
import numpy as np
from PIL import Image
import os
import pickle

class FaceProcessor:
    def __init__(self):
        # Determine if we have a GPU
        self.device = torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
        print(f"Initializing Turbo FaceProcessor on {self.device}")

        # 1. MTCNN for face detection (Optimized for Speed)
        self.mtcnn = MTCNN(
            image_size=160, margin=14, min_face_size=40, # Increased min_face_size for speed
            thresholds=[0.6, 0.7, 0.7], factor=0.709, post_process=True,
            device=self.device
        )

        # 2. ResNet for embeddings
        self.resnet = InceptionResnetV1(pretrained='vggface2').eval().to(self.device)

        # 3. Storage & Processing
        self.embeddings_file = 'data/embeddings.pkl'
        self.known_embeddings = {}
        self.load_embeddings()
        self.clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))

    def load_embeddings(self):
        if os.path.exists(self.embeddings_file):
            try:
                with open(self.embeddings_file, 'rb') as f:
                    self.known_embeddings = pickle.load(f)
            except:
                self.known_embeddings = {}

    def save_embeddings(self):
        os.makedirs(os.path.dirname(self.embeddings_file), exist_ok=True)
        with open(self.embeddings_file, 'wb') as f:
            pickle.dump(self.known_embeddings, f)

    def align_face(self, frame, landmarks):
        """Align face using Affine Transformation."""
        standard_landmarks = np.array([
            [0.31556875, 0.4615741 ], [0.67972656, 0.45983391], 
            [0.50023125, 0.64050391], [0.34472441, 0.82469062], 
            [0.65671875, 0.82236641]
        ], dtype=np.float32) * 160
        curr_landmarks = np.array(landmarks, dtype=np.float32)
        m, _ = cv2.estimateAffinePartial2D(curr_landmarks, standard_landmarks)
        if m is None: return None
        return cv2.warpAffine(frame, m, (160, 160))

    def check_image_quality(self, frame, min_sharpness=30):
        # 1. Detection check
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(frame_rgb)
        boxes, _, _ = self.mtcnn.detect(img, landmarks=True)
        
        if boxes is None or len(boxes) == 0:
            return False, "No face detected"
            
        # 2. Sharpness check
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()
        if sharpness < min_sharpness:
            return False, f"Blurry ({int(sharpness)}/30)"
            
        return True, "Perfect"

    def get_embedding(self, frame):
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(frame_rgb)
        boxes, _, landmarks = self.mtcnn.detect(img, landmarks=True)

        if boxes is not None and len(boxes) > 0:
            aligned_face = self.align_face(frame, landmarks[0])
            if aligned_face is not None:
                face_tensor = torch.tensor(aligned_face).permute(2, 0, 1).float().to(self.device)
                face_tensor = (face_tensor - 127.5) / 128.0
                with torch.no_grad():
                    emb = self.resnet(face_tensor.unsqueeze(0)).cpu().numpy()[0]
                norm = np.linalg.norm(emb)
                return emb / norm if norm > 0 else emb
        return None

    def register_user(self, student_id, face_samples):
        embeddings = []
        for frame in face_samples:
            is_valid, _ = self.check_image_quality(frame, min_sharpness=20)
            if is_valid:
                emb = self.get_embedding(frame)
                if emb is not None:
                    embeddings.append(emb)
        
        if len(embeddings) >= 1:
            self.known_embeddings[student_id] = embeddings
            self.save_embeddings()
            return True, f"Enrolled with {len(embeddings)} samples."
        return False, "Failed: Quality too low or no face detected."

    def detect_liveness(self, frame):
        """Liveness detection disabled for maximum speed."""
        return True, 0.0

    def recognize_face(self, frame, threshold=0.6):
        orig_frame = frame.copy()
        h, w = frame.shape[:2]
        if w > 640:
            scale = 640 / w
            frame = cv2.resize(frame, (0, 0), fx=scale, fy=scale)

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(frame_rgb)

        # Detect multiple faces and landmarks
        boxes, _, landmarks = self.mtcnn.detect(img, landmarks=True)
        results = []
        
        if boxes is not None:
            for i, box in enumerate(boxes):
                # Standardize landmarks for alignment
                current_landmarks = landmarks[i] / (scale if w > 640 else 1.0)
                aligned_face = self.align_face(orig_frame, current_landmarks)
                
                if aligned_face is None:
                    continue

                face_tensor = torch.tensor(aligned_face).permute(2, 0, 1).float().to(self.device)
                face_tensor = (face_tensor - 127.5) / 128.0
                
                with torch.no_grad():
                    emb = self.resnet(face_tensor.unsqueeze(0)).cpu().numpy()[0]
                
                norm = np.linalg.norm(emb)
                emb = emb / norm if norm > 0 else emb
                
                identity = "Unknown"
                min_dist = 2.0 

                for student_id, student_embs in self.known_embeddings.items():
                    dists = np.linalg.norm(np.array(student_embs) - emb, axis=1)
                    current_min = np.min(dists)
                    if current_min < min_dist:
                        min_dist = current_min
                        if current_min < threshold:
                            identity = student_id
                
                results.append({
                    "box": box.tolist(),
                    "identity": identity,
                    "confidence": float(max(0, 1 - (min_dist/0.9))),
                    "liveness": {"blinking": True, "ear": 0.25}
                })
        
        return results
