"""
Configuration de l'application web (variables d'environnement) — aucune valeur secrète dans le code.

Variables reconnues :
  FIREBASE_CREDENTIALS_JSON   contenu JSON de la clé de compte de service (Render : variable secrète).
                              Accepte aussi le JSON encodé en base64.
  FIREBASE_CREDENTIALS_FILE   chemin d'un fichier de clé local (tests sur votre PC) ; par défaut
                              « firebase-key.json » à la racine du projet (ignoré par Git).
  FIREBASE_PROJECT_ID         projet attendu (défaut : dnd-table-5e) ; un avertissement est émis si la clé
                              appartient à un autre projet.
  STORAGE_BACKEND             « firestore » (défaut) ou « memory » (essai sans Firebase : tout est perdu à l'arrêt).
  TABLE_CODE                  code d'accès de la table : exigé pour toute écriture (fiches, jets, chat).
                              Vide = table ouverte (déconseillé en ligne).
  TABLE_ID                    identifiant de la table / campagne (défaut : « principale ») : sépare les journaux
                              de chat de plusieurs campagnes dans le même projet Firebase.
  TABLE_NAME                  nom affiché dans le lobby.
  CHAT_HISTORY                nombre de messages gardés en mémoire et envoyés à l'ouverture (défaut 150).
"""
from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Lit un fichier .env local (tests sur PC) sans dépendance ; les variables déjà définies gagnent."""
    path = PROJECT_DIR / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        os.environ.setdefault(key, value)


@dataclass
class Settings:
    storage_backend: str = "firestore"
    project_id: str = "dnd-table-5e"
    credentials_json: str = ""
    credentials_file: str = ""
    table_code: str = ""
    table_id: str = "principale"
    table_name: str = "Table D&D 5e"
    chat_history: int = 150
    warnings: list[str] = field(default_factory=list)

    @property
    def write_protected(self) -> bool:
        return bool(self.table_code)

    def credentials_info(self) -> dict | None:
        """Clé de service : variable d'environnement (JSON brut ou base64), sinon fichier local."""
        raw = self.credentials_json.strip()
        if raw:
            if not raw.startswith("{"):
                try:
                    raw = base64.b64decode(raw).decode("utf-8")
                except (ValueError, UnicodeDecodeError) as exc:
                    raise RuntimeError("FIREBASE_CREDENTIALS_JSON n'est ni du JSON ni du base64 valide.") from exc
            try:
                return json.loads(raw)
            except json.JSONDecodeError as exc:
                raise RuntimeError("FIREBASE_CREDENTIALS_JSON contient un JSON invalide : {}".format(exc)) from exc
        path = Path(self.credentials_file) if self.credentials_file else PROJECT_DIR / "firebase-key.json"
        if not path.is_absolute():
            path = PROJECT_DIR / path
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
        return None


def load_settings() -> Settings:
    _load_dotenv()
    env = os.environ.get
    try:
        history = max(20, min(1000, int(env("CHAT_HISTORY", "150"))))
    except ValueError:
        history = 150
    s = Settings(
        storage_backend=(env("STORAGE_BACKEND", "firestore") or "firestore").strip().lower(),
        project_id=(env("FIREBASE_PROJECT_ID", "dnd-table-5e") or "dnd-table-5e").strip(),
        credentials_json=env("FIREBASE_CREDENTIALS_JSON", "") or "",
        credentials_file=env("FIREBASE_CREDENTIALS_FILE", "") or env("GOOGLE_APPLICATION_CREDENTIALS", "") or "",
        table_code=(env("TABLE_CODE", "") or "").strip(),
        table_id=(env("TABLE_ID", "principale") or "principale").strip(),
        table_name=(env("TABLE_NAME", "Table D&D 5e") or "Table D&D 5e").strip(),
        chat_history=history,
    )
    if s.storage_backend not in ("firestore", "memory"):
        raise RuntimeError("STORAGE_BACKEND doit valoir « firestore » ou « memory ».")
    if not s.table_code:
        s.warnings.append("TABLE_CODE est vide : n'importe qui peut modifier les fiches et écrire dans le chat.")
    return s
