"""Contrôle des fichiers suivis ou de l'index, sans afficher de valeur sensible."""
import argparse
import base64
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [re.compile(pattern) for pattern in (
    rb'AIza[0-9A-Za-z_-]{35}', rb'gh[pousr]_[0-9A-Za-z]{30,}',
    rb'github_pat_[0-9A-Za-z_]{40,}', rb'AKIA[0-9A-Z]{16}',
    rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
)]


def forbidden(path):
    parts = Path(path).parts
    if path == '.env.example':
        return False
    return (any(part.startswith(('.env', '.venv')) or part in (
        '.git', '.drafts', '.bootstrap', '.python', '.cache', 'models', 'site', '__pycache__') for part in parts)
        or Path(path).suffix.lower() in ('.pem', '.key', '.p12', '.pfx', '.pyc')
        or Path(path).name.startswith('credentials'))


def inspect_files(files, secret_values=()):
    failures = []
    secrets = [value.encode('utf-8') for value in secret_values if value and len(value) >= 10]
    secrets += [base64.b64encode(value) for value in list(secrets)]
    for path, content in files:
        if forbidden(path):
            failures.append((path, 'fichier local ou confidentiel interdit'))
        elif any(value in content for value in secrets) or any(pattern.search(content) for pattern in PATTERNS):
            failures.append((path, 'valeur sensible potentielle'))
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staged', action='store_true')
    args = parser.parse_args()
    known = [os.getenv('GEMINI_API_KEY', '')]
    if (ROOT / '.env').exists():
        from dotenv import dotenv_values
        values = dotenv_values(ROOT / '.env')
        known.extend(value for name, value in values.items() if any(token in name for token in ('KEY', 'TOKEN', 'PASSWORD', 'SECRET')) and value)
    paths = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    files = []
    for path in filter(None, paths):
        content = subprocess.check_output(['git', 'show', ':' + path], cwd=ROOT) if args.staged else (ROOT / path).read_bytes()
        files.append((path, content))
    failures = inspect_files(files, known)
    if failures:
        for path, reason in failures:
            print(f'Publication bloquée : {path} — {reason}. Valeur non affichée.')
        raise SystemExit(1)
    print(f'Contrôle terminé : {len(files)} fichiers ; aucune valeur sensible détectée.')


if __name__ == '__main__':
    main()
