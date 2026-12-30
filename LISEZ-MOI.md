# Nuit Express

Le site se met à jour tout seul, environ une fois par heure, à partir de letterboxd.com/nuitexpress.

## Installer (une seule fois, environ 10 minutes, sur ordinateur)

1. **Crée ton compte** sur github.com (gratuit), si possible avec le nom d'utilisateur `nuitexpress`.
2. **Crée le dépôt** : bouton **+** en haut à droite, **New repository**. Nom exact : `nuitexpress.github.io` (ou `TONNOM.github.io` si ton nom est différent). Laisse **Public**, coche **Add a README file**, puis **Create repository**.
3. **Envoie les fichiers** : **Add file**, **Upload files**. Glisse tout le contenu du dossier décompressé (`build.py`, `prochaine.txt`, `LISEZ-MOI.md`, et les dossiers `data`, `gabarits`, `images`). Puis **Commit changes**.
4. **Règle la publication** : **Settings**, **Pages**, puis sous **Source** choisis **GitHub Actions**.
5. **Active la mise à jour** : ouvre [ce lien qui remplit tout](https://github.com/nuitexpress/nuitexpress.github.io/new/main?filename=.github/workflows/update.yml&value=name%3A%20Mise%20%C3%A0%20jour%20de%20Nuit%20Express%0Aon%3A%0A%20%20schedule%3A%0A%20%20%20%20-%20cron%3A%20%2717%20%2A%20%2A%20%2A%20%2A%27%0A%20%20push%3A%0A%20%20%20%20branches%3A%20%5Bmain%5D%0A%20%20workflow_dispatch%3A%0Apermissions%3A%0A%20%20contents%3A%20write%0A%20%20pages%3A%20write%0A%20%20id-token%3A%20write%0Aconcurrency%3A%0A%20%20group%3A%20nuit-express%0A%20%20cancel-in-progress%3A%20false%0Ajobs%3A%0A%20%20site%3A%0A%20%20%20%20runs-on%3A%20ubuntu-latest%0A%20%20%20%20environment%3A%0A%20%20%20%20%20%20name%3A%20github-pages%0A%20%20%20%20%20%20url%3A%20%24%7B%7B%20steps.page.outputs.page_url%20%7D%7D%0A%20%20%20%20steps%3A%0A%20%20%20%20%20%20-%20uses%3A%20actions%2Fcheckout%40v4%0A%20%20%20%20%20%20-%20uses%3A%20actions%2Fsetup-python%40v5%0A%20%20%20%20%20%20%20%20with%3A%0A%20%20%20%20%20%20%20%20%20%20python-version%3A%20%273.12%27%0A%20%20%20%20%20%20-%20run%3A%20python%20build.py%0A%20%20%20%20%20%20-%20name%3A%20Garder%20les%20nouvelles%20donn%C3%A9es%0A%20%20%20%20%20%20%20%20run%3A%20%7C%0A%20%20%20%20%20%20%20%20%20%20git%20config%20user.name%20%22Nuit%20Express%22%0A%20%20%20%20%20%20%20%20%20%20git%20config%20user.email%20%22actions%40users.noreply.github.com%22%0A%20%20%20%20%20%20%20%20%20%20git%20add%20data%20images%0A%20%20%20%20%20%20%20%20%20%20git%20diff%20--cached%20--quiet%20%7C%7C%20%28git%20commit%20-m%20%22Nouvelles%20donn%C3%A9es%20Letterboxd%22%20%26%26%20git%20pull%20--rebase%20%26%26%20git%20push%29%0A%20%20%20%20%20%20-%20uses%3A%20actions%2Fupload-pages-artifact%40v3%0A%20%20%20%20%20%20%20%20with%3A%0A%20%20%20%20%20%20%20%20%20%20path%3A%20site%0A%20%20%20%20%20%20-%20id%3A%20page%0A%20%20%20%20%20%20%20%20uses%3A%20actions%2Fdeploy-pages%40v4%0A), puis clique sur **Commit changes**.
   Si ton nom est différent, ou si la page est vide : **Add file**, **Create new file**, nomme-le `.github/workflows/update.yml` et colle le texte en bas de ce guide.
6. Attends deux minutes. Ton site est sur `https://nuitexpress.github.io`.

Si l'onglet **Actions** montre une croix rouge, ouvre-la, clique sur **Re-run all jobs**. Si elle revient, envoie-moi une capture.

## Publier une analyse

Publie ton texte sur Letterboxd, comme d'habitude, **avec la date du jour** comme date de visionnage (crée une nouvelle entrée, même si tu as déjà vu le film). Le flux de Letterboxd ne montre que les 10 dernières entrées du journal, classées par date : un texte ajouté à un vieux visionnage peut passer inaperçu.

- Plus de 2 500 caractères : le texte devient une analyse, avec sa page.
- Plus court : il reste seulement sur Letterboxd.
- La première ligne, si elle est courte et en gras, devient le titre.

L'adresse reprend le nom du film sur Letterboxd, par exemple `https://nuitexpress.github.io/you-can-see-everything/` ou `https://nuitexpress.github.io/yi-yi/`.

## Annoncer la prochaine analyse

Modifie `prochaine.txt` : le film sur la première ligne, le détail sur la deuxième. L'annonce disparaît toute seule quand l'analyse sort. Écris le titre comme sur Letterboxd.

## Ajouter des photos à une analyse

Sans rien faire, l'analyse prend l'affiche du film. Pour mettre tes photos, ajoute-les en `.jpg` dans `images/NOM-DU-FILM/` (le même nom que dans l'adresse) :

- `couverture.jpg` : la grande image du haut
- `04.jpg` : une photo placée après le 4e paragraphe, `08.jpg` après le 8e, etc.

## Texte du fichier update.yml

```yaml
name: Mise à jour de Nuit Express
on:
  schedule:
    - cron: '17 * * * *'
  push:
    branches: [main]
  workflow_dispatch:
permissions:
  contents: write
  pages: write
  id-token: write
concurrency:
  group: nuit-express
  cancel-in-progress: false
jobs:
  site:
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.page.outputs.page_url }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: python build.py
      - name: Garder les nouvelles données
        run: |
          git config user.name "Nuit Express"
          git config user.email "actions@users.noreply.github.com"
          git add data images
          git diff --cached --quiet || (git commit -m "Nouvelles données Letterboxd" && git pull --rebase && git push)
      - uses: actions/upload-pages-artifact@v3
        with:
          path: site
      - id: page
        uses: actions/deploy-pages@v4
```
