import streamlit as st

from utils.api_client import (
    APIError,
    delete_document,
    download_document_url,
    is_authenticated,
    list_documents,
    preview_document,
    reindex_document,
    upload_document,
)

st.set_page_config(page_title="Documents — Ceiba RAG Agent", page_icon="📄", layout="wide")

if not is_authenticated():
    st.warning("Veuillez vous connecter depuis la page d'accueil.")
    st.stop()

st.title("📄 Gestion des documents")

with st.expander("⬆️ Uploader un nouveau document", expanded=True):
    uploaded_files = st.file_uploader(
        "Glissez-déposez vos fichiers (PDF, DOCX, PPTX, XLSX, CSV, TXT, MD, HTML)",
        type=["pdf", "docx", "pptx", "xlsx", "csv", "txt", "md", "html", "htm"],
        accept_multiple_files=True,
    )
    author = st.text_input("Auteur (optionnel)")

    if uploaded_files and st.button("Indexer les fichiers sélectionnés", type="primary"):
        progress = st.progress(0.0, text="Indexation en cours...")
        for i, file in enumerate(uploaded_files):
            try:
                upload_document(file, author=author or None)
                st.toast(f"✅ {file.name} indexé avec succès")
            except APIError as exc:
                st.error(f"❌ Échec pour {file.name} : {exc.detail}")
            progress.progress((i + 1) / len(uploaded_files))
        st.rerun()

st.divider()

col_search, col_refresh = st.columns([5, 1])
with col_search:
    search = st.text_input("🔎 Rechercher par nom de fichier")
with col_refresh:
    st.write("")
    if st.button("🔄 Actualiser", use_container_width=True, help="L'indexation se fait en arrière-plan — actualisez pour voir le statut à jour"):
        st.rerun()

try:
    data = list_documents(page=1, page_size=100, search=search or None)
except APIError as exc:
    st.error(f"Impossible de charger les documents : {exc.detail}")
    st.stop()

st.caption(f"{data['total']} document(s)")

status_icons = {
    "pending": "⏳",
    "indexing": "⚙️",
    "indexed": "✅",
    "failed": "❌",
}

for doc in data["items"]:
    with st.container(border=True):
        col1, col2, col3 = st.columns([3, 1.5, 1.5])
        with col1:
            st.markdown(f"**{status_icons.get(doc['status'], '')} {doc['original_filename']}**")
            st.caption(
                f"Type : {doc['file_type']} · Taille : {doc['file_size'] / 1024:.1f} Ko · "
                f"Version : {doc['version']} · Chunks : {doc['chunk_count']} · Langue : {doc.get('language') or '—'}"
            )
            if doc["status"] == "failed" and doc.get("error_message"):
                st.error(doc["error_message"])
        with col2:
            st.link_button("⬇️ Télécharger", download_document_url(doc["id"]), use_container_width=True)
            if st.button("👁️ Aperçu", key=f"preview_{doc['id']}", use_container_width=True):
                st.session_state[f"show_preview_{doc['id']}"] = True
        with col3:
            if st.button("🔄 Réindexer", key=f"reindex_{doc['id']}", use_container_width=True):
                try:
                    reindex_document(doc["id"])
                    st.toast("Réindexation lancée")
                    st.rerun()
                except APIError as exc:
                    st.error(exc.detail)
            if st.button("🗑️ Supprimer", key=f"delete_{doc['id']}", use_container_width=True):
                try:
                    delete_document(doc["id"])
                    st.toast("Document supprimé")
                    st.rerun()
                except APIError as exc:
                    st.error(exc.detail)

        if st.session_state.get(f"show_preview_{doc['id']}"):
            try:
                st.text_area("Aperçu du contenu extrait", preview_document(doc["id"]), height=200)
            except APIError as exc:
                st.error(exc.detail)
