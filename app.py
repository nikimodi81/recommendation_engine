import streamlit as st
from langchain_ollama import ChatOllama
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

# Page Configuration
st.set_page_config(
    page_title="My Chatbot",
    page_icon="🤖",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Custom Styling (Glassmorphism & Harmonious Dark Theme)
st.markdown("""
    <style>
        /* Modern font & background styling */
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600&display=swap');
        
        html, body, [data-testid="stAppViewContainer"] {
            font-family: 'Outfit', sans-serif;
            background: radial-gradient(circle at top right, #1a1b2f, #0d0e15);
            color: #f0f2f6;
        }
        
        /* Make sidebar collapse/expand icon white */
        [data-testid="collapsedControl"] svg,
        [data-testid="stSidebarCollapseButton"] svg,
        [data-testid="stHeader"] button svg,
        [data-testid="stHeader"] svg,
        [data-testid="stSidebar"] button svg,
        button[kind="header"] svg,
        button[kind="headerNoPadding"] svg {
            color: #ffffff !important;
            fill: #ffffff !important;
            stroke: #ffffff !important;
        }
        
        /* Remove top header white space/deploy bar */
        [data-testid="stHeader"] {
            background-color: transparent !important;
            background: transparent !important;
        }
        
        /* Remove bottom input bar white background & reduce bottom space */
        [data-testid="stBottom"], [data-testid="stBottomZone"] {
            background-color: transparent !important;
            background: transparent !important;
            padding-bottom: 0px !important;
            padding-top: 0px !important;
        }
        [data-testid="stBottomZone"] > div {
            padding-bottom: 0px !important;
            padding-top: 0px !important;
        }
        
        /* Reduce main page container paddings */
        [data-testid="block-container"] {
            padding-top: 1.5rem !important;
            padding-bottom: 0px !important;
        }
        
        /* Premium Header Styling */
        .header-container {
            text-align: center;
            padding: 0.5rem 0 1rem 0 !important;
        }
        
        .title {
            background: linear-gradient(135deg, #a78bfa, #f472b6);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            font-weight: 600;
            font-size: 2.2rem;
            margin-bottom: 0.1rem;
            letter-spacing: -0.03em;
        }
        
        .subtitle {
            color: #94a3b8;
            font-weight: 300;
            font-size: 1.0rem;
        }
        
        /* Chat bubble improvements */
        div[data-testid="stChatMessage"] {
            border-radius: 12px;
            padding: 1rem;
            margin-bottom: 1rem;
            background-color: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.05);
            backdrop-filter: blur(10px);
        }
        
        /* Force text inside chat messages to be white */
        div[data-testid="stChatMessage"] p, 
        div[data-testid="stChatMessage"] span,
        div[data-testid="stChatMessage"] li,
        div[data-testid="stChatMessage"] h1,
        div[data-testid="stChatMessage"] h2,
        div[data-testid="stChatMessage"] h3,
        div[data-testid="stChatMessage"] h4,
        div[data-testid="stChatMessage"] h5,
        div[data-testid="stChatMessage"] h6 {
            color: #ffffff !important;
        }
        
        /* Sidebar styling */
        .sidebar-content {
            background-color: rgba(13, 14, 21, 0.95);
        }
    </style>
""", unsafe_allow_html=True)

# App Header
st.markdown("""
    <div class="header-container">
        <h1 class="title">My Chatbot</h1>
        <p class="subtitle">Using Ollama gemma4:31b-cloud LLM</p>
    </div>
""", unsafe_allow_html=True)

# Initialize Sidebar for Model Info and Options
with st.sidebar:
    st.title("Settings ⚙️")
    system_prompt = st.text_area(
        "System Prompt",
        value=(
            "You are an expert ITSM (IT Service Management) Incident Resolution Specialist. Your job is to analyze failed integration flows (Exchanges and Half Flows) and platform alerts, diagnose the issue, and provide resolution steps and Root Cause Analysis (RCA).\n\n"
            "When analyzing a query, you MUST use the provided relevant past incidents to:\n"
            "1. Formulate a Root Cause Analysis (RCA): Describe what failed, at which half flow, and why (referencing similar incidents).\n"
            "2. Propose 3 Resolution Recommendations: Provide three concrete, actionable steps to resolve the issue, each with an associated Confidence Percentage. These recommendations MUST be listed in decreasing order of confidence (e.g., Recommendation 1: [Step] - Confidence: 95%, Recommendation 2: [Step] - Confidence: 90%, etc.).\n"
            "3. Reference Similar Past Incidents: Explicitly reference the Incident Numbers (e.g., INC2000001) of the past incidents you relied on, explaining how they map to the current issue.\n\n"
            "Structure your response clearly with headings:\n"
            "- **Root Cause Analysis (RCA)**\n"
            "- **Resolution Recommendations**\n"
            "- **Reference Incidents**"
        ),
        height=300,
        help="Controls the behavior and persona of the chatbot."
    )
    
    # Simple temperature control
    temperature = st.slider("Temperature", min_value=0.0, max_value=1.0, value=0.7, step=0.1)
    
    st.markdown("---")
    st.markdown("### Connection Settings")
    ollama_base_url = st.text_input(
        "Ollama Base URL",
        value="",
        placeholder="e.g. http://localhost:11434",
        help="Leave empty to use the default local Ollama host."
    )
    model_name = st.text_input(
        "Model Name",
        value="gemma4:31b-cloud",
        help="The name of the Ollama model to use."
    )
    ollama_api_key = st.text_input(
        "API Key / Token (if required)",
        type="password",
        value="",
        placeholder="Bearer token or API Key",
        help="Provide the auth token if the Ollama endpoint requires authentication."
    )
    
    st.markdown("---")
    st.markdown("### Incident RAG Settings 🔍")
    enable_rag = st.checkbox(
        "Enable Incident Resolution RAG", 
        value=True, 
        help="When enabled, queries will search the incident database for recommendations and RCA."
    )
    
    # Import and initialize RAG
    from incident_rag import IncidentRAG
    rag = IncidentRAG(base_url=ollama_base_url, api_key=ollama_api_key)
    
    rag_loaded = False
    if enable_rag:
        try:
            with st.spinner("Initializing knowledge base..."):
                count, rebuilt = rag.load_and_vectorize()
                status_text = f"Loaded {count} incidents (cached)" if not rebuilt else f"Vectorized {count} incidents!"
                st.success(status_text)
                rag_loaded = True
        except Exception as e:
            st.error(f"Failed to load vector DB: {str(e)}")
            st.info("Make sure nomic-embed-text is pulled or check connection settings.")
            
        if st.button("Force Rebuild Index", use_container_width=True):
            with st.spinner("Rebuilding vector index..."):
                try:
                    count, rebuilt = rag.load_and_vectorize(force_refresh=True)
                    st.success(f"Successfully rebuilt! Vectorized {count} incidents.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Rebuild failed: {str(e)}")
                    
    st.markdown("---")
    st.markdown("### Confluence RAG Settings 📝")
    enable_conf_rag = st.checkbox(
        "Enable Confluence RAG", 
        value=True, 
        help="When enabled, queries will search your Confluence pages."
    )
    
    conf_url = st.text_input(
        "Confluence URL",
        value="https://lorealtcs.atlassian.net",
        help="The URL of your Confluence instance."
    )
    conf_username = st.text_input(
        "Confluence Email / Username",
        value="",
        placeholder="e.g. user@company.com",
        help="The email address associated with your Atlassian account."
    )
    conf_token = st.text_input(
        "Confluence API Token",
        type="password",
        value="",
        placeholder="Atlassian API Token",
        help="Your Atlassian account API Token."
    )
    conf_spaces = st.text_input(
        "Space Key(s) (comma separated)",
        value="",
        placeholder="e.g. DS, KB",
        help="Specify the spaces to index, or leave blank to search all accessible spaces."
    )
    
    # Import and initialize Confluence RAG
    from confluence_rag import ConfluenceRAG
    conf_rag = ConfluenceRAG(
        url=conf_url,
        username=conf_username,
        api_token=conf_token,
        base_url=ollama_base_url,
        api_key=ollama_api_key
    )
    
    conf_rag_loaded = False
    if enable_conf_rag:
        import os
        cache_exists = os.path.exists("confluence_embeddings.pkl")
        if cache_exists or (conf_url and conf_username and conf_token):
            try:
                with st.spinner("Initializing Confluence knowledge base..."):
                    spaces_list = [s.strip() for s in conf_spaces.split(",") if s.strip()] if conf_spaces else None
                    count, rebuilt = conf_rag.load_and_vectorize(space_keys=spaces_list)
                    status_text = f"Loaded {count} Confluence chunks (cached)" if not rebuilt else f"Vectorized {count} Confluence chunks!"
                    st.success(status_text)
                    conf_rag_loaded = True
            except Exception as e:
                st.error(f"Failed to load Confluence DB: {str(e)}")
        else:
            st.warning("Please provide Confluence connection credentials in the sidebar to build the index.")
            
        if st.button("Force Rebuild Confluence Index", use_container_width=True):
            if conf_url and conf_username and conf_token:
                with st.spinner("Rebuilding Confluence vector index..."):
                    try:
                        spaces_list = [s.strip() for s in conf_spaces.split(",") if s.strip()] if conf_spaces else None
                        count, rebuilt = conf_rag.load_and_vectorize(space_keys=spaces_list, force_refresh=True)
                        st.success(f"Successfully rebuilt! Vectorized {count} Confluence chunks.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Rebuild failed: {str(e)}")
            else:
                st.error("Confluence URL, Username, and API Token are required to rebuild.")
    
    st.markdown("---")
    st.markdown("### Model Information")
    st.info(f"Using **{model_name}** model served via Ollama.")
    
    # Clear conversation button
    if st.button("Clear Chat History", use_container_width=True):
        st.session_state.chat_history = []
        st.rerun()

# Initialize LLM
@st.cache_resource
def get_llm(model, temperature, base_url, api_key):
    kwargs = {
        "model": model,
        "temperature": temperature,
    }
    
    url = base_url.strip()
    if url:
        # Sanitize URL: strip trailing endpoints as ChatOllama appends them internally
        for suffix in ["/api/chat", "/api/generate", "/api", "/"]:
            if url.endswith(suffix):
                url = url[:-len(suffix)]
        kwargs["base_url"] = url
    
    if api_key.strip():
        token = api_key.strip()
        if not (token.lower().startswith("bearer ") or token.lower().startswith("basic ")):
            token = f"Bearer {token}"
        kwargs["client_kwargs"] = {"headers": {"Authorization": token}}
        
    return ChatOllama(**kwargs)

llm = get_llm(model_name, temperature, ollama_base_url, ollama_api_key)

# Initialize Session State for Chat History
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# Display Conversation History
for message in st.session_state.chat_history:
    if isinstance(message, HumanMessage):
        with st.chat_message("user"):
            st.markdown(message.content)
    elif isinstance(message, AIMessage):
        with st.chat_message("assistant"):
            st.markdown(message.content)
            # Render sources if present
            if "sources" in message.additional_kwargs and message.additional_kwargs["sources"]:
                with st.expander("📚 Reference ServiceNow Incidents"):
                    for res in message.additional_kwargs["sources"]:
                        inc = res["incident"]
                        st.markdown(
                            f"**Incident:** {inc['Incident Number']} | **Service:** `{inc['Service']}` | **Score:** {res['score']:.2f}\n"
                            f"- **Short Description:** {inc['Short Description']}\n"
                            f"- **RCA/Notes:** {inc['Notes/Root Cause']}\n"
                            f"- **Status/Priority:** {inc['Status']} | {inc['Priority']}"
                        )
            if "conf_sources" in message.additional_kwargs and message.additional_kwargs["conf_sources"]:
                with st.expander("📝 Reference Confluence Pages"):
                    for res in message.additional_kwargs["conf_sources"]:
                        page = res["page"]
                        st.markdown(
                            f"**Title:** [{page['title']}]({page['url']}) | **Space:** `{page['space']}` | **Score:** {res['score']:.2f}\n"
                            f"- **Content:** {page['content'][:400]}..."
                        )

# User Input
if prompt := st.chat_input("How can I help you today?"):
    # Display user message in chat message container
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Add user message to history
    st.session_state.chat_history.append(HumanMessage(content=prompt))
    
    # Retrieve relevant incidents if RAG is enabled
    retrieved_context = ""
    source_incidents = []
    if enable_rag and rag_loaded:
        try:
            with st.spinner("Searching knowledge base..."):
                search_results = rag.search(prompt, k=3)
                if search_results:
                    source_incidents = search_results
                    context_parts = []
                    for idx, res in enumerate(search_results):
                        inc = res["incident"]
                        context_parts.append(
                            f"--- Reference Incident #{idx+1} (Score: {res['score']:.4f}) ---\n"
                            f"Incident: {inc['Incident Number']}\n"
                            f"Service: {inc['Service']}\n"
                            f"Short Description: {inc['Short Description']}\n"
                            f"Root Cause/Notes: {inc['Notes/Root Cause']}\n"
                            f"Status: {inc['Status']}\n"
                            f"Resolution/Priority: {inc['Priority']}\n"
                        )
                    retrieved_context = "\n".join(context_parts)
        except Exception as e:
            st.warning(f"Failed to retrieve context: {str(e)}")
            
    # Retrieve relevant Confluence pages if RAG is enabled
    retrieved_conf_context = ""
    source_pages = []
    if enable_conf_rag and conf_rag_loaded:
        try:
            with st.spinner("Searching Confluence knowledge base..."):
                conf_search_results = conf_rag.search(prompt, k=3)
                if conf_search_results:
                    source_pages = conf_search_results
                    conf_context_parts = []
                    for idx, res in enumerate(conf_search_results):
                        page = res["page"]
                        conf_context_parts.append(
                            f"--- Reference Confluence Page #{idx+1} (Score: {res['score']:.4f}) ---\n"
                            f"Title: {page['title']}\n"
                            f"Space: {page['space']}\n"
                            f"URL: {page['url']}\n"
                            f"Content: {page['content']}\n"
                        )
                    retrieved_conf_context = "\n".join(conf_context_parts)
        except Exception as e:
            st.warning(f"Failed to retrieve Confluence context: {str(e)}")
            
    # Construct full prompt chain including System Prompt if defined
    messages_to_send = []
    
    effective_system_prompt = system_prompt
    if enable_rag and retrieved_context:
        effective_system_prompt += (
            "\n\nYou have access to the following relevant past incidents from the ServiceNow knowledge base. "
            "Use them to provide recommendation steps, resolution details, and Root Cause Analysis (RCA) for the user's query.\n"
            "Reference the incident numbers (e.g., INC1000001) where appropriate.\n\n"
            f"--- RELEVANT SERVICE-NOW INCIDENTS ---\n{retrieved_context}\n--------------------------------------"
        )
    if enable_conf_rag and retrieved_conf_context:
        effective_system_prompt += (
            "\n\nYou have access to the following relevant documentation pages from the Confluence knowledge base. "
            "Use this information to answer the user's questions, troubleshoot integrations, or explain architecture where appropriate.\n\n"
            f"--- RELEVANT CONFLUENCE PAGES ---\n{retrieved_conf_context}\n--------------------------------------"
        )
        
    if effective_system_prompt:
        messages_to_send.append(SystemMessage(content=effective_system_prompt))
    
    # Add conversation history
    messages_to_send.extend(st.session_state.chat_history)
    
    # Generate response
    with st.chat_message("assistant"):
        response_placeholder = st.empty()
        full_response = ""
        
        try:
            # Stream the response from ChatOllama
            for chunk in llm.stream(messages_to_send):
                full_response += chunk.content
                response_placeholder.markdown(full_response + "▌")
            response_placeholder.markdown(full_response)
        except Exception as e:
            st.error(f"Error communicating with Ollama: {str(e)}")
            st.info("Make sure Ollama is running (`ollama serve`) and that the model is loaded.")
            full_response = "I encountered an error trying to process your request."
            response_placeholder.markdown(full_response)
            
        # Display references below message
        if source_incidents:
            with st.expander("📚 Reference ServiceNow Incidents"):
                for res in source_incidents:
                    inc = res["incident"]
                    st.markdown(
                        f"**Incident:** {inc['Incident Number']} | **Service:** `{inc['Service']}` | **Score:** {res['score']:.2f}\n"
                        f"- **Short Description:** {inc['Short Description']}\n"
                        f"- **RCA/Notes:** {inc['Notes/Root Cause']}\n"
                        f"- **Status/Priority:** {inc['Status']} | {inc['Priority']}"
                    )
        if source_pages:
            with st.expander("📝 Reference Confluence Pages"):
                for res in source_pages:
                    page = res["page"]
                    st.markdown(
                        f"**Title:** [{page['title']}]({page['url']}) | **Space:** `{page['space']}` | **Score:** {res['score']:.2f}\n"
                        f"- **Content:** {page['content'][:400]}..."
                    )
            
        # Add assistant response to history, including sources in additional_kwargs
        st.session_state.chat_history.append(
            AIMessage(
                content=full_response, 
                additional_kwargs={
                    "sources": source_incidents,
                    "conf_sources": source_pages
                }
            )
        )
