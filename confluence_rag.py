import os
import pickle
import re
import numpy as np
from atlassian import Confluence
from bs4 import BeautifulSoup
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

CACHE_FILE = "confluence_embeddings.pkl"

class ConfluenceRAG:
    def __init__(self, url, username, api_token, base_url="", api_key=""):
        self.url = url.strip() if url else ""
        self.username = username.strip() if username else ""
        self.api_token = api_token.strip() if api_token else ""
        self.base_url = base_url.strip()
        self.api_key = api_key.strip()
        self.pages = []
        self.embeddings_matrix = None

        # Configure embeddings kwargs (same model as incident RAG)
        self.embed_kwargs = {
            "model": "nomic-embed-text",
        }
        if self.base_url:
            url_clean = self.base_url
            for suffix in ["/api/chat", "/api/generate", "/api", "/"]:
                if url_clean.endswith(suffix):
                    url_clean = url_clean[:-len(suffix)]
            self.embed_kwargs["base_url"] = url_clean
            
        if self.api_key:
            token = self.api_key
            if not (token.lower().startswith("bearer ") or token.lower().startswith("basic ")):
                token = f"Bearer {token}"
            self.embed_kwargs["client_kwargs"] = {"headers": {"Authorization": token}}

    def _get_embeddings_client(self):
        return OllamaEmbeddings(**self.embed_kwargs)

    def _clean_html(self, html_content):
        """Helper to extract clean readable text from HTML storage format."""
        if not html_content:
            return ""
        # Use BeautifulSoup to strip HTML tags
        soup = BeautifulSoup(html_content, "html.parser")
        text = soup.get_text(separator=" ")
        # Clean up multiple whitespaces
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def load_and_vectorize(self, space_keys=None, force_refresh=False):
        """
        Fetch pages from Confluence or load from local cache if available.
        space_keys: list of space keys to query, e.g., ["DS"]
        """
        # Try loading from cache first
        if not force_refresh and os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, "rb") as f:
                    cache = pickle.load(f)
                    if "pages" in cache and "embeddings" in cache:
                        self.pages = cache["pages"]
                        self.embeddings_matrix = np.array(cache["embeddings"])
                        return len(self.pages), False
            except Exception as e:
                # If cache read fails, re-vectorize
                pass

        if not self.url or not self.username or not self.api_token:
            raise ValueError("Confluence credentials (URL, Username, API Token) are required to build the index.")

        # Initialize Atlassian Confluence Client
        confluence = Confluence(
            url=self.url,
            username=self.username,
            password=self.api_token,
            cloud=True
        )

        all_pages_data = []

        # If spaces are not provided, try to fetch all accessible spaces
        spaces_to_query = space_keys if space_keys else []
        if not spaces_to_query:
            try:
                # Fetch first page of spaces (up to 50 spaces)
                space_list = confluence.get_all_spaces(start=0, limit=50)
                spaces_to_query = [s["key"] for s in space_list.get("results", [])]
            except Exception as e:
                # If we cannot fetch spaces, default to a common default or throw
                raise RuntimeError(f"Could not automatically retrieve spaces: {str(e)}. Please specify Space Keys.")

        print(f"Fetching from spaces: {spaces_to_query}")
        
        for space in spaces_to_query:
            try:
                start_index = 0
                limit_index = 50
                while True:
                    pages_chunk = confluence.get_all_pages_from_space(
                        space=space,
                        start=start_index,
                        limit=limit_index,
                        expand="body.storage"
                    )
                    if not pages_chunk:
                        break
                    
                    for p in pages_chunk:
                        title = p.get("title", "")
                        body_html = p.get("body", {}).get("storage", {}).get("value", "")
                        clean_body = self._clean_html(body_html)
                        
                        all_pages_data.append({
                            "id": p.get("id"),
                            "title": title,
                            "body": clean_body,
                            "space": space,
                            "url": f"{self.url}/wiki/spaces/{space}/pages/{p.get('id')}"
                        })
                        
                    if len(pages_chunk) < limit_index:
                        break
                    start_index += limit_index
            except Exception as e:
                # Log error and continue to other spaces
                print(f"Error fetching space {space}: {str(e)}")

        if not all_pages_data:
            raise ValueError(f"No pages found in the specified space(s): {spaces_to_query}")

        # Chunk the page bodies
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
        self.pages = []
        texts_to_embed = []

        for p in all_pages_data:
            chunks = splitter.split_text(p["body"])
            for idx, chunk in enumerate(chunks):
                chunk_record = {
                    "page_id": p["id"],
                    "title": p["title"],
                    "space": p["space"],
                    "url": p["url"],
                    "chunk_id": f"{p['id']}_chunk_{idx}",
                    "content": f"Space: {p['space']} | Title: {p['title']}\n\nContent: {chunk}"
                }
                self.pages.append(chunk_record)
                texts_to_embed.append(chunk_record["content"])

        if not texts_to_embed:
            raise ValueError("No text content extracted from pages to vectorize.")

        # Embed documentation chunks
        embedder = self._get_embeddings_client()
        embeddings = embedder.embed_documents(texts_to_embed)
        self.embeddings_matrix = np.array(embeddings)

        # Cache the vectorized content
        try:
            with open(CACHE_FILE, "wb") as f:
                pickle.dump({
                    "pages": self.pages,
                    "embeddings": embeddings
                }, f)
        except Exception as e:
            pass

        return len(self.pages), True

    def search(self, query, k=3):
        if not self.pages or self.embeddings_matrix is None:
            raise ValueError("Confluence Knowledge base not loaded or vectorized.")

        embedder = self._get_embeddings_client()
        query_embedding = np.array(embedder.embed_query(query))

        norms = np.linalg.norm(self.embeddings_matrix, axis=1, keepdims=True)
        normalized_matrix = self.embeddings_matrix / np.maximum(norms, 1e-9)

        query_norm = np.linalg.norm(query_embedding)
        normalized_query = query_embedding / max(query_norm, 1e-9)

        similarities = np.dot(normalized_matrix, normalized_query)
        top_indices = np.argsort(similarities)[::-1][:k]

        results = []
        for idx in top_indices:
            results.append({
                "page": self.pages[idx],
                "score": float(similarities[idx]),
                "text": self.pages[idx]["content"]
            })
            
        return results
