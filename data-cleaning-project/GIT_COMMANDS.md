# Git and GitHub Commands

Run these commands from the folder where you want to create the project.

## 1. Create and enter the project folder

If you downloaded the completed project folder, only enter it:

```bash
cd data-cleaning-project
```

For a new project created manually:

```bash
mkdir data-cleaning-project
cd data-cleaning-project
```

## 2. Initialize Git and review the files

```bash
git init
git status
```

## 3. Stage and commit the project

```bash
git add .
git status
git commit -m "Complete e-commerce data cleaning project"
```

## 4. Rename the default branch to `main`

```bash
git branch -M main
```

## 5. Create an empty GitHub repository

On GitHub, create a new repository named `data-cleaning-project`. Do not add a README, license, or `.gitignore` on GitHub because those files already exist locally.

## 6. Connect the local repository

Replace `<your-username>` with your GitHub username:

```bash
git remote add origin https://github.com/<your-username>/data-cleaning-project.git
git remote -v
```

## 7. Push the project

```bash
git push -u origin main
```

## Commands for later updates

```bash
git status
git add .
git commit -m "Describe the update"
git push
```

If the `origin` remote already exists and must be corrected, inspect it before changing it:

```bash
git remote -v
git remote set-url origin https://github.com/<your-username>/data-cleaning-project.git
```

