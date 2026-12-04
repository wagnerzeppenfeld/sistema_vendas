import os
import zipfile
from datetime import datetime

PASTA_ORIGEM = "."
NOME_ZIP = f"sistema_gestao_whitelabel_{datetime.now().strftime('%Y%m%d_%H%M')}.zip"

IGNORAR_ARQUIVOS = {
    "empacotar_venda.py",
    "sistema_loja.db",
    ".secret_key",
    ".DS_Store",
}
IGNORAR_PASTAS = {
    "__pycache__",
    ".git",
    ".vscode",
    "venv",
    ".venv",
}
EXTENSOES_IGNORADAS = {".db", ".sqlite", ".sqlite3", ".pyc", ".zip"}

def gerar_pacote_venda():
    arquivos_adicionados = 0
    with zipfile.ZipFile(NOME_ZIP, "w", zipfile.ZIP_DEFLATED) as zipf:
        for raiz, pastas, arquivos in os.walk(PASTA_ORIGEM):
            pastas[:] = [p for p in pastas if p not in IGNARAR_PASTAS]

            for arquivo in arquivos:
                caminho_completo = os.path.join(raiz, arquivo)
                caminho_relativo = os.path.relpath(caminho_completo, PASTA_ORIGEM)
                _, ext = os.path.splitext(arquivo.lower())

                if (
                    arquivo in IGNORAR_ARQUIVOS
                    or ext in EXTENSOES_IGNORADAS
                    or arquivo.endswith(".zip")
                ):
                    continue

                zipf.write(caminho_completo, caminho_relativo)
                arquivos_adicionados += 1

    print(f"Pacote '{NOME_ZIP}' gerado com sucesso! ({arquivos_adicionados} arquivos incluídos)")

if __name__ == "__main__":
    gerar_pacote_venda()
