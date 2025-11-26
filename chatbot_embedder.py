import psycopg2
import openai
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.feature_extraction.text import TfidfVectorizer
import json
import re
from typing import List, Dict, Tuple
import os
from datetime import datetime

# Set your OpenAI API key
openai.api_key = os.getenv('OPENAI_API_KEY')

class WayHomeRAGChatbot:
    def __init__(self, db_host="localhost", db_name="wayhome_data"):
        self.db_host = db_host
        self.db_name = db_name
        self.documents = []
        self.embeddings = []
        self.vectorizer = None
        self.load_data()
        self.create_embeddings()
    
    def load_data(self):
        """Load all scraped data from PostgreSQL database"""
        try:
            conn = psycopg2.connect(
                host=self.db_host,
                dbname=self.db_name,
            )
            
            cur = conn.cursor()
            cur.execute("""
                SELECT website_url, content, content_length, scraped_at 
                FROM wayhome_data_table 
                WHERE content IS NOT NULL 
                AND content NOT LIKE 'Error:%'
                ORDER BY scraped_at DESC
            """)
            
            rows = cur.fetchall()
            
            for row in rows:
                url, content, content_length, scraped_at = row
                
                # Split content into chunks for better retrieval
                chunks = self.split_into_chunks(content, max_chunk_size=500)
                
                for i, chunk in enumerate(chunks):
                    self.documents.append({
                        'url': url,
                        'content': chunk,
                        'chunk_id': i,
                        'scraped_at': scraped_at,
                        'source_domain': self.extract_domain(url)
                    })
            
            cur.close()
            conn.close()
            
            print(f"Loaded {len(self.documents)} document chunks from database")
            
        except Exception as e:
            print(f"Error loading data: {str(e)}")
            self.documents = []
    
    def split_into_chunks(self, text: str, max_chunk_size: int = 500) -> List[str]:
        """Split text into smaller chunks for better retrieval"""
        if not text or len(text) < max_chunk_size:
            return [text]
        
        # Split by sentences first
        sentences = re.split(r'[.!?]+', text)
        chunks = []
        current_chunk = ""
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
                
            # If adding this sentence would exceed chunk size, save current chunk
            if len(current_chunk) + len(sentence) > max_chunk_size and current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = sentence
            else:
                current_chunk += " " + sentence if current_chunk else sentence
        
        # Add the last chunk
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def extract_domain(self, url: str) -> str:
        """Extract domain from URL for source attribution"""
        try:
            from urllib.parse import urlparse
            return urlparse(url).netloc
        except:
            return url
    
    def create_embeddings(self):
        """Create TF-IDF embeddings for all document chunks"""
        if not self.documents:
            print("No documents to embed")
            return
        
        # Extract text content from documents
        texts = [doc['content'] for doc in self.documents]
        
        # Create TF-IDF vectorizer
        self.vectorizer = TfidfVectorizer(
            max_features=5000,
            stop_words='english',
            ngram_range=(1, 2),
            max_df=0.8,
            min_df=2
        )
        
        # Fit and transform documents
        try:
            self.embeddings = self.vectorizer.fit_transform(texts)
            print(f"Created embeddings for {len(texts)} document chunks")
        except Exception as e:
            print(f"Error creating embeddings: {str(e)}")
            self.embeddings = []
    
    def find_relevant_documents(self, query: str, top_k: int = 5) -> List[Dict]:
        """Find most relevant documents for a given query"""
        if not self.vectorizer or len(self.embeddings) == 0:
            return []
        
        try:
            # Transform query using the same vectorizer
            query_embedding = self.vectorizer.transform([query])
            
            # Calculate cosine similarity
            similarities = cosine_similarity(query_embedding, self.embeddings).flatten()
            
            # Get top k most similar documents
            top_indices = np.argsort(similarities)[::-1][:top_k]
            
            relevant_docs = []
            for idx in top_indices:
                if similarities[idx] > 0.1:  # Only include documents with reasonable similarity
                    doc = self.documents[idx].copy()
                    doc['similarity'] = similarities[idx]
                    relevant_docs.append(doc)
            
            return relevant_docs
            
        except Exception as e:
            print(f"Error finding relevant documents: {str(e)}")
            return []
    
    def generate_response(self, user_query: str) -> str:
        """Generate response using OpenAI API with relevant context"""
        try:
            # Find relevant documents
            relevant_docs = self.find_relevant_documents(user_query, top_k=3)
            
            # Build context from relevant documents
            context = ""
            sources = []
            
            for doc in relevant_docs:
                context += f"\nFrom {doc['source_domain']}: {doc['content']}\n"
                if doc['source_domain'] not in sources:
                    sources.append(doc['source_domain'])
            
            # Create system message with context
            system_message = f"""You are a helpful assistant that provides information about housing assistance, social services, and support resources. 

Use the following context to answer the user's question. If the context doesn't contain relevant information, say so and provide general guidance if appropriate.

Context from reliable sources:
{context}

Always be empathetic and helpful. If providing specific program information, mention that users should verify current eligibility requirements and application processes directly with the relevant organizations."""

            # Generate response using OpenAI
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": user_query}
                ],
                max_tokens=500,
                temperature=0.7
            )
            
            answer = response.choices[0].message.content.strip()
            
            # Add sources if any were used
            if sources:
                answer += f"\n\nSources: {', '.join(sources)}"
            
            return answer
            
        except Exception as e:
            return f"I apologize, but I encountered an error while processing your question: {str(e)}. Please try rephrasing your question or contact support for assistance."
    
    def chat_loop(self):
        """Interactive chat loop"""
        print("WayHome Assistant - Housing and Social Services Help")
        print("=" * 50)
        print("Ask me about housing assistance, financial aid, disability services, and more!")
        print("Type 'quit' to exit\n")
        
        while True:
            try:
                user_input = input("You: ").strip()
                
                if user_input.lower() in ['quit', 'exit', 'bye']:
                    print("Assistant: Thank you for using WayHome Assistant. Take care!")
                    break
                
                if not user_input:
                    continue
                
                print("Assistant: ", end="", flush=True)
                response = self.generate_response(user_input)
                print(response)
                print()
                
            except KeyboardInterrupt:
                print("\nAssistant: Goodbye! Take care!")
                break
            except Exception as e:
                print(f"Assistant: I encountered an error: {str(e)}. Please try again.")
                print()
    
    def batch_test_queries(self, queries: List[str]):
        """Test the chatbot with a batch of queries"""
        print("Testing chatbot with sample queries...")
        print("=" * 50)
        
        for i, query in enumerate(queries, 1):
            print(f"\nTest {i}: {query}")
            print("-" * 30)
            response = self.generate_response(query)
            print(f"Response: {response}")
            print()


def main():
    """Main function to run the chatbot"""
    
    # Initialize the chatbot
    print("Initializing WayHome RAG Chatbot...")
    chatbot = WayHomeRAGChatbot()
    
    # Sample test queries
    test_queries = [
        "I need help finding emergency shelter",
        "What financial assistance is available for utility bills?",
        "How can I get help with transportation costs?",
        "I need food assistance for my family",
        "What disability benefits are available?",
        "How do I apply for housing vouchers?",
        "I need help finding a job",
        "What identification documents do I need?"
    ]
    
    # Option to run tests or start interactive mode
    mode = input("Choose mode - (1) Interactive chat, (2) Test queries, (3) Both: ")
    
    if mode == "2":
        chatbot.batch_test_queries(test_queries)
    elif mode == "3":
        chatbot.batch_test_queries(test_queries)
        input("\nPress Enter to start interactive chat...")
        chatbot.chat_loop()
    else:
        chatbot.chat_loop()


if __name__ == "__main__":
    # Make sure to set your OpenAI API key as an environment variable:
    # export OPENAI_API_KEY="your-api-key-here"
    
    if not os.getenv('OPENAI_API_KEY'):
        print("Warning: OPENAI_API_KEY environment variable not set!")
        print("Please set it with: export OPENAI_API_KEY='your-api-key-here'")
        print("Or set it in your script directly (not recommended for production)")
    
    main()