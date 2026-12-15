name: Atualizar Dados da Câmara de Coelho Neto

on:
  schedule:
    # Executa automaticamente todos os dias às 08:00 e às 20:00 (Horário de Brasília / UTC-3)
    - cron: '0 11,23 * * *'
  # Permite rodar manualmente pela aba Actions do GitHub a qualquer momento
  workflow_dispatch:

permissions:
  contents: write

jobs:
  coletar-dados:
    runs-on: ubuntu-latest

    steps:
      - name: Baixar código do repositório
        uses: actions/checkout@v4

      - name: Configurar Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Instalar bibliotecas de coleta e leitura de PDF
        run: |
          python -m pip install --upgrade pip
          pip install requests beautifulsoup4 pdfplumber

      - name: Executar robô scraper.py
        run: python scraper.py

      - name: Salvar dados.json atualizado no repositório
        run: |
          git config --local user.email "github-actions[bot]@users.noreply.github.com"
          git config --local user.name "Radar Coelho Neto Bot"
          git add dados.json
          if git diff --staged --quiet; then
            echo "Nenhuma alteração nova nos dados oficiais."
          else
            git commit -m "chore: atualiza dados legislativos de Coelho Neto [skip ci]"
            git push
          fi
