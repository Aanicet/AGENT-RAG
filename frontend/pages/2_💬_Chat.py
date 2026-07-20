import streamlit as st

from utils.api_client import (
    APIError,
    ask,
    available_models,
    delete_conversation,
    export_conversation,
    get_conversation,
    is_authenticated,
    list_conversations,
    update_conversation,
)

st.set_page_config(page_title="Chat — Ceiba RAG Agent", page_icon="💬", layout="wide")

if not is_authenticated():
    st.warning("Veuillez vous connecter depuis la page d'accueil.")
    st.stop()

if "active_conversation_id" not in st.session_state:
    st.session_state["active_conversation_id"] = None

with st.sidebar:
    st.subheader("💬 Conversations")

    if st.button("➕ Nouvelle conversation", use_container_width=True):
        st.session_state["active_conversation_id"] = None
        st.rerun()

    try:
        models = available_models()
    except APIError:
        models = ["claude-opus-4-8", "claude-sonnet-5", "claude-haiku-4-5"]
    selected_model = st.selectbox("Modèle IA", models, index=0)

    st.divider()

    try:
        conversations = list_conversations()
    except APIError as exc:
        conversations = []
        st.error(exc.detail)

    for conv in conversations:
        label = ("⭐ " if conv["is_favorite"] else "") + conv["title"]
        col_a, col_b = st.columns([4, 1])
        with col_a:
            if st.button(label, key=f"conv_{conv['id']}", use_container_width=True):
                st.session_state["active_conversation_id"] = conv["id"]
                st.rerun()
        with col_b:
            if st.button("🗑️", key=f"del_{conv['id']}"):
                delete_conversation(conv["id"])
                if st.session_state["active_conversation_id"] == conv["id"]:
                    st.session_state["active_conversation_id"] = None
                st.rerun()

st.title("💬 Assistant documentaire")

active_id = st.session_state["active_conversation_id"]
messages = []
if active_id:
    try:
        conversation = get_conversation(active_id)
        messages = conversation["messages"]

        col_title, col_fav, col_export = st.columns([4, 1, 1.3])
        with col_title:
            st.caption(f"Conversation : {conversation['title']}")
        with col_fav:
            fav_label = "⭐ Retirer" if conversation["is_favorite"] else "☆ Favori"
            if st.button(fav_label):
                update_conversation(active_id, is_favorite=not conversation["is_favorite"])
                st.rerun()
        with col_export:
            with st.popover("⬇️ Exporter", use_container_width=True):
                for label, export_format, extension, mime in [
                    ("Markdown (.md)", "markdown", "md", "text/markdown"),
                    ("Word (.docx)", "docx", "docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                    ("PDF (.pdf)", "pdf", "pdf", "application/pdf"),
                ]:
                    st.download_button(
                        label,
                        data=export_conversation(active_id, export_format),
                        file_name=f"{conversation['title'][:50]}.{extension}",
                        mime=mime,
                        key=f"export_{export_format}",
                        use_container_width=True,
                    )
    except APIError as exc:
        st.error(exc.detail)

for message in messages:
    with st.chat_message("user" if message["role"] == "user" else "assistant"):
        st.markdown(message["content"])
        if message.get("sources"):
            with st.expander("📚 Sources"):
                for src in message["sources"]:
                    page_info = f", page {src['page']}" if src.get("page") else ""
                    st.markdown(f"**{src['filename']}{page_info}** — pertinence : {src['relevance_score']:.2f}")
                    st.caption(src["excerpt"])

prompt = st.chat_input("Posez votre question sur vos documents...")

if prompt:
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Recherche dans la base documentaire et génération de la réponse..."):
            try:
                response = ask(
                    message=prompt,
                    conversation_id=active_id,
                    model=selected_model,
                )
            except APIError as exc:
                st.error(f"Erreur : {exc.detail}")
                st.stop()

        st.markdown(response["content"])

        if response["sources"]:
            with st.expander("📚 Sources"):
                for src in response["sources"]:
                    page_info = f", page {src['page']}" if src.get("page") else ""
                    st.markdown(f"**{src['filename']}{page_info}** — pertinence : {src['relevance_score']:.2f}")
                    st.caption(src["excerpt"])

        st.caption(
            f"Modèle : {response['model']} · "
            f"Temps de réponse : {response['response_time_ms']} ms · "
            f"Coût estimé : ${response['cost_usd']:.5f}"
        )

    st.session_state["active_conversation_id"] = response["conversation_id"]
    st.rerun()
