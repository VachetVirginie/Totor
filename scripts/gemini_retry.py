"""Réessais bornés des erreurs serveur, sans bascule de modèle ni de facturation."""
import time

TRANSIENT = {500, 502, 503, 504}
DELAYS = (20, 40)


def gemini_call(operation, label):
    from google.genai import errors
    for attempt in range(len(DELAYS) + 1):
        try:
            return operation()
        except errors.APIError as error:
            code = getattr(error, 'code', None)
            if code in TRANSIENT and attempt < len(DELAYS):
                delay = DELAYS[attempt]
                print(f'{label} : Google est temporairement indisponible (HTTP {code}). Nouvel essai dans {delay} secondes.', flush=True)
                time.sleep(delay)
                continue
            if code == 429:
                message = 'Quota ou limite de débit atteint. Attendre la remise à disposition du quota avant de relancer.'
            elif code == 404:
                message = 'Modèle indisponible pour ce compte. Vérifier la variable du modèle.'
            elif code in TRANSIENT:
                message = 'Google reste temporairement indisponible après trois tentatives. Relancer plus tard.'
            else:
                message = 'La requête a été refusée. Vérifier la configuration dans AI Studio.'
            raise RuntimeError(f'{label} : erreur Google HTTP {code}. {message} Aucune facturation activée par le script.') from None
