import threading
import uuid
from datetime import datetime

import chromadb
import onnxruntime
from chromadb.api.types import DefaultEmbeddingFunction
from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2

import core
import persona

class TextModel(DefaultEmbeddingFunction):
    """Chroma's own text model, but loaded once. Chroma loads it again for every
    message, which takes time and lets Digit's memory use grow and grow."""
    KEEP_SECONDS = 300 # Loaded for this long after the last use

    def __init__(self):
        super().__init__()
        self.lock = threading.Lock() # Digit's answers come from different threads
        self.model = None
        self.timer = None

    def __call__(self, input):
        with self.lock:
            if self.model is None: self.model = self.load()
            if self.timer: self.timer.cancel()
            self.timer = threading.Timer(self.KEEP_SECONDS, self.unload)
            self.timer.daemon = True
            self.timer.start()
            # One text at a time: 32 at once need 370 MB more for a moment, and aren't faster
            return [vector for text in input for vector in self.model([text])]

    def load(self):
        model = ONNXMiniLM_L6_V2(preferred_providers=["CPUExecutionProvider"])
        model._download_model_if_not_exists()
        options = onnxruntime.SessionOptions()
        options.log_severity_level = 3
        options.enable_cpu_mem_arena = False # Gives memory back after each use
        options.intra_op_num_threads = 2
        path = model.DOWNLOAD_PATH / model.EXTRACTED_FOLDER_NAME / "model.onnx"
        model.model = onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        return model

    def unload(self):
        with self.lock: self.model = None

class MemoryManager:
    MAX_DISTANCE = 1.5 # Higher means less related

    def __init__(self, db_path="./memory_db"):
        self.client = chromadb.PersistentClient(path=db_path)
        text_model = TextModel()
        self.collection = self.client.get_or_create_collection(name="user_interactions", embedding_function=text_model)
        self.core = core.Core(text_model) # What Digit has learned from all this
        self.has_new = True # Maybe something the core hasn't gone over yet

    def add_memory(self, text, metadata=None):
        """Saves a piece of text to the long-term memory."""
        if metadata is None:
            metadata = {}
        if not self.core.learning or core.is_private(text): return

        # Add timestamp if not present
        if "timestamp" not in metadata:
            metadata["timestamp"] = datetime.now().isoformat()

        self.collection.add(
            documents=[text],
            metadatas=[metadata],
            ids=[str(uuid.uuid4())]
        )
        self.has_new = True
        print("Memory stored.")

    def get_relevant_context(self, query, n_results=3):
        """Retrieves things the user said before that fit the query, best first."""
        results = self.collection.query(
            query_texts=[query],
            n_results=10,
            where={"core": {"$ne": "learned"}} # The core knows those better, and only the latest state
        )
        if not results["documents"]:
            return []

        memories = []
        for text, distance in zip(results["documents"][0], results["distances"][0]):
            if distance > self.MAX_DISTANCE:
                break
            text = self.words_of_user(text)
            if persona.is_about_user(text) and text not in memories:
                memories.append(text)
        return memories[:n_results]

    def recall(self, message, recent=(), most=3, user_name=""):
        """What Digit knows that fits the message: (facts for the model, the same in the user's own words)."""
        facts = [f for f in self.core.fitting_facts(message, most) if not f["said"] or f["said"] not in recent]
        raw = [text for text in self.get_relevant_context(message) if text not in recent and persona.find_user_name(text) in (None, user_name)][:most - len(facts)] # Not an old name
        return [f["text"] for f in facts] + [f'The user said: "{text}"' for text in raw], [f["said"] or f["text"] for f in facts] + raw

    @staticmethod
    def words_of_user(text):
        """Older entries also hold the AI's reply, which it would only repeat."""
        return text[len("User: "):].split("\nAI: ", 1)[0] if text.startswith("User: ") else text

    # --- For the core ---

    def not_reviewed(self, most=40):
        """[(id, what the user said, when)] that the core hasn't gone over yet, oldest first."""
        found = self.collection.get(where={"core": {"$nin": ["learned", "seen"]}}, include=["documents", "metadatas"])
        entries = []
        for name, text, about in zip(found["ids"], found["documents"], found["metadatas"]):
            try: when = datetime.fromisoformat((about or {}).get("timestamp", "")).timestamp()
            except ValueError: when = 0.0
            entries.append((name, self.words_of_user(text), when))
        return sorted(entries, key=lambda entry: entry[2])[:most]

    def mark_reviewed(self, name, learned):
        self.collection.update(ids=[name], metadatas=[{"core": "learned" if learned else "seen"}])

    def forget(self, is_gone):
        """Deletes the messages for which is_gone(what the user said) is true. Returns how many."""
        found = self.collection.get(include=["documents"])
        gone = [name for name, text in zip(found["ids"], found["documents"]) if is_gone(self.words_of_user(text))]
        for start in range(0, len(gone), 100): self.collection.delete(ids=gone[start:start + 100])
        return len(gone)
