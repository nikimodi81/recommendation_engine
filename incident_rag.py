import os
import pickle
import numpy as np
import pandas as pd
from langchain_ollama import OllamaEmbeddings

CACHE_FILE = "incident_embeddings.pkl"
EXCEL_FILE = "servicenow_incidents_export.xlsx"

class IncidentRAG:
    def __init__(self, base_url="", api_key=""):
        self.base_url = base_url.strip()
        self.api_key = api_key.strip()
        self.incidents = []
        self.embeddings_matrix = None
        
        # Configure embeddings kwargs
        self.embed_kwargs = {
            "model": "nomic-embed-text",
        }
        if self.base_url:
            # Strip trailing endpoints just like app.py
            url = self.base_url
            for suffix in ["/api/chat", "/api/generate", "/api", "/"]:
                if url.endswith(suffix):
                    url = url[:-len(suffix)]
            self.embed_kwargs["base_url"] = url
            
        if self.api_key:
            token = self.api_key
            if not (token.lower().startswith("bearer ") or token.lower().startswith("basic ")):
                token = f"Bearer {token}"
            # Inject authorization header
            self.embed_kwargs["client_kwargs"] = {"headers": {"Authorization": token}}

    def _get_embeddings_client(self):
        return OllamaEmbeddings(**self.embed_kwargs)

    def _format_incident(self, row):
        return (
            f"Incident Number: {row.get('Incident Number', '')}\n"
            f"Service: {row.get('Service', '')}\n"
            f"Priority: {row.get('Priority', '')}\n"
            f"Status: {row.get('Status', '')}\n"
            f"Assignment Group: {row.get('Assignment Group', '')}\n"
            f"Assigned To: {row.get('Assigned To', '')}\n"
            f"Short Description: {row.get('Short Description', '')}\n"
            f"Notes/Root Cause: {row.get('Notes/Root Cause', '')}"
        )

    def load_and_vectorize(self, force_refresh=False):
        if not os.path.exists(EXCEL_FILE):
            raise FileNotFoundError(f"Excel data source not found: {EXCEL_FILE}")
            
        file_mtime = os.path.getmtime(EXCEL_FILE)
        
        # Try loading from cache
        if not force_refresh and os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, "rb") as f:
                    cache = pickle.load(f)
                    if cache.get("mtime") == file_mtime and "incidents" in cache and "embeddings" in cache:
                        self.incidents = cache["incidents"]
                        self.embeddings_matrix = np.array(cache["embeddings"])
                        return len(self.incidents), False
            except Exception as e:
                # If cache read fails, we will simply re-vectorize
                pass
                
        # Load from Excel
        df = pd.read_excel(EXCEL_FILE)
        df = df.fillna("")
        
        self.incidents = df.to_dict(orient="records")
        texts_to_embed = [self._format_incident(row) for row in self.incidents]
        
        # Initialize LangChain Ollama Embeddings client
        embedder = self._get_embeddings_client()
        embeddings = embedder.embed_documents(texts_to_embed)
        
        self.embeddings_matrix = np.array(embeddings)
        
        # Save to cache
        try:
            with open(CACHE_FILE, "wb") as f:
                pickle.dump({
                    "mtime": file_mtime,
                    "incidents": self.incidents,
                    "embeddings": embeddings
                }, f)
        except Exception as e:
            # Logging or passing is fine
            pass
            
        return len(self.incidents), True

    def search(self, query, k=3):
        if not self.incidents or self.embeddings_matrix is None:
            raise ValueError("Knowledge base not loaded or vectorized.")
            
        embedder = self._get_embeddings_client()
        query_embedding = np.array(embedder.embed_query(query))
        
        # Calculate cosine similarity
        # Normalized vectors
        norms = np.linalg.norm(self.embeddings_matrix, axis=1, keepdims=True)
        # Avoid division by zero
        normalized_matrix = self.embeddings_matrix / np.maximum(norms, 1e-9)
        
        query_norm = np.linalg.norm(query_embedding)
        normalized_query = query_embedding / max(query_norm, 1e-9)
        
        similarities = np.dot(normalized_matrix, normalized_query)
        
        # Get top k indices
        top_indices = np.argsort(similarities)[::-1][:k]
        
        results = []
        for idx in top_indices:
            results.append({
                "incident": self.incidents[idx],
                "score": float(similarities[idx]),
                "text": self._format_incident(self.incidents[idx])
            })
            
        return results
