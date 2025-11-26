import chromadb
import uuid
from datetime import datetime

class MemoryManager:
    def __init__(self, db_path="./memory_db"):
        self.client = chromadb.PersistentClient(path=db_path)
        self.collection = self.client.get_or_create_collection(name="user_interactions")

    def add_memory(self, text, metadata=None):
        """Saves a piece of text to the long-term memory."""
        if metadata is None:
            metadata = {}
        
        # Add timestamp if not present
        if "timestamp" not in metadata:
            metadata["timestamp"] = datetime.now().isoformat()

        self.collection.add(
            documents=[text],
            metadatas=[metadata],
            ids=[str(uuid.uuid4())]
        )
        print(f"Memory stored: {text[:50]}...")

    def get_relevant_context(self, query, n_results=3):
        """Retrieves the most relevant memories for a given query."""
        results = self.collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        # Flatten the list of documents
        if results["documents"]:
            return results["documents"][0]
        return []
