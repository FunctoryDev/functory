# services/dynamic_pricing.py
"""
Service d'exécution du pricing dynamique.

Le créateur d'une fonction peut définir un script de pricing personnalisé
qui calcule le prix en fonction des inputs de la fonction.

Le script doit définir une fonction:
    def calculate_price(inputs: dict) -> float
        '''Retourne le prix en dollars ($).'''

Exemple pour une fonction qui traite des PDFs:
    import fitz  # PyMuPDF

    def calculate_price(inputs: dict) -> float:
        '''Prix basé sur le nombre de pages du PDF.'''
        file_data = inputs.get("file", {})
        file_b64 = file_data.get("file_b64", "")

        if not file_b64:
            return 0.01  # Prix minimum

        # Décoder et compter les pages
        import base64
        pdf_bytes = base64.b64decode(file_b64)
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        num_pages = len(doc)
        doc.close()

        # 0.001$ par page, minimum 0.01$
        return max(0.01, num_pages * 0.001)
"""

import base64
import io
import sys
import traceback
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple

# Limite de temps d'exécution du script de pricing (en secondes)
PRICING_TIMEOUT_SEC = 10

# Prix minimum et maximum autorisés (en $)
MIN_PRICE_USD = 0.0
MAX_PRICE_USD = 1000.0

# Modules autorisés dans le sandbox
ALLOWED_MODULES = {
    "base64",
    "json",
    "math",
    "re",
    "datetime",
    "io",
    "struct",
    "hashlib",
    "collections",
    "itertools",
    "functools",
    "operator",
    "decimal",
    "fractions",
    "statistics",
    # Modules pour traiter les fichiers
    "fitz",  # PyMuPDF pour PDFs
    "PIL",   # Pillow pour images
    "csv",
    "xml",
}


class PricingExecutionError(Exception):
    """Erreur lors de l'exécution du script de pricing."""
    pass


class PricingValidationError(Exception):
    """Erreur de validation du prix retourné."""
    pass


def _coerce_input_types(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convertit les valeurs string en types appropriés (int, float, bool).

    Les formulaires HTML retournent toujours des strings, mais les scripts
    de pricing attendent souvent des nombres. Cette fonction tente de
    convertir automatiquement les valeurs.
    """
    def coerce_value(value: Any) -> Any:
        if value is None:
            return None

        # Si c'est déjà un type primitif correct, le retourner tel quel
        if isinstance(value, (int, float, bool)) and not isinstance(value, str):
            return value

        # Si c'est un dict, récursivement convertir ses valeurs
        if isinstance(value, dict):
            return {k: coerce_value(v) for k, v in value.items()}

        # Si c'est une liste, récursivement convertir ses éléments
        if isinstance(value, list):
            return [coerce_value(v) for v in value]

        # Tenter de convertir les strings
        if isinstance(value, str):
            s = value.strip()

            # Empty string
            if not s:
                return s

            # Boolean
            if s.lower() in ('true', 'false'):
                return s.lower() == 'true'

            # Integer (include negative)
            if s.lstrip('-').isdigit():
                try:
                    return int(s)
                except ValueError:
                    pass

            # Float (include decimals and negative)
            try:
                # Check if it looks like a float
                if '.' in s or 'e' in s.lower():
                    return float(s)
            except ValueError:
                pass

        return value

    return {k: coerce_value(v) for k, v in inputs.items()}


def _create_sandbox_globals() -> Dict[str, Any]:
    """Crée un environnement d'exécution limité pour le script de pricing."""
    import builtins

    # Fonctions builtins autorisées
    safe_builtins = {
        'abs': builtins.abs,
        'all': builtins.all,
        'any': builtins.any,
        'bin': builtins.bin,
        'bool': builtins.bool,
        'bytes': builtins.bytes,
        'callable': builtins.callable,
        'chr': builtins.chr,
        'dict': builtins.dict,
        'divmod': builtins.divmod,
        'enumerate': builtins.enumerate,
        'filter': builtins.filter,
        'float': builtins.float,
        'format': builtins.format,
        'frozenset': builtins.frozenset,
        'getattr': builtins.getattr,
        'hasattr': builtins.hasattr,
        'hash': builtins.hash,
        'hex': builtins.hex,
        'int': builtins.int,
        'isinstance': builtins.isinstance,
        'issubclass': builtins.issubclass,
        'iter': builtins.iter,
        'len': builtins.len,
        'list': builtins.list,
        'map': builtins.map,
        'max': builtins.max,
        'min': builtins.min,
        'next': builtins.next,
        'oct': builtins.oct,
        'ord': builtins.ord,
        'pow': builtins.pow,
        'print': builtins.print,  # Pour debug
        'range': builtins.range,
        'repr': builtins.repr,
        'reversed': builtins.reversed,
        'round': builtins.round,
        'set': builtins.set,
        'slice': builtins.slice,
        'sorted': builtins.sorted,
        'str': builtins.str,
        'sum': builtins.sum,
        'tuple': builtins.tuple,
        'type': builtins.type,
        'zip': builtins.zip,
        # Exceptions
        'Exception': builtins.Exception,
        'ValueError': builtins.ValueError,
        'TypeError': builtins.TypeError,
        'KeyError': builtins.KeyError,
        'IndexError': builtins.IndexError,
        'AttributeError': builtins.AttributeError,
    }

    # Import restreint
    def restricted_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name.split('.')[0] not in ALLOWED_MODULES:
            raise ImportError(f"Module '{name}' is not allowed in pricing scripts")
        return __builtins__['__import__'](name, globals, locals, fromlist, level)

    safe_builtins['__import__'] = restricted_import

    return {
        '__builtins__': safe_builtins,
        '__name__': '__pricing__',
        '__doc__': None,
    }


def execute_pricing_code(
    pricing_code: str,
    inputs: Dict[str, Any],
    timeout_sec: float = PRICING_TIMEOUT_SEC,
) -> Tuple[float, Optional[str]]:
    """
    Exécute le script de pricing avec les inputs donnés.

    Le script de pricing doit définir une fonction calculate_price() avec
    les mêmes paramètres que la fonction main() de la fonction publiée.

    Par exemple, si main(file: UploadFile, options: dict), alors:
    - calculate_price(file: UploadFile, options: dict) -> float

    Les inputs sont passés comme **kwargs à calculate_price().

    Args:
        pricing_code: Le code Python du script de pricing
        inputs: Les inputs de la fonction (même format que pour la fonction principale)
        timeout_sec: Timeout d'exécution

    Returns:
        Tuple (price_usd, error_message)
        - price_usd: Le prix calculé en dollars
        - error_message: None si succès, message d'erreur sinon

    Raises:
        PricingExecutionError: Si l'exécution échoue
        PricingValidationError: Si le prix retourné est invalide
    """
    import signal
    import inspect

    # Timeout handler
    def timeout_handler(signum, frame):
        raise TimeoutError(f"Pricing script exceeded {timeout_sec}s timeout")

    # Configurer le timeout (seulement sur Unix)
    if hasattr(signal, 'SIGALRM'):
        old_handler = signal.signal(signal.SIGALRM, timeout_handler)
        signal.alarm(int(timeout_sec))

    try:
        # Créer l'environnement sandbox
        sandbox_globals = _create_sandbox_globals()
        sandbox_locals = {}

        # Exécuter le code pour définir calculate_price
        try:
            exec(pricing_code, sandbox_globals, sandbox_locals)
        except SyntaxError as e:
            return 0.0, f"Syntax error in pricing script: {e}"
        except Exception as e:
            return 0.0, f"Error loading pricing script: {e}"

        # Vérifier que calculate_price existe
        if 'calculate_price' not in sandbox_locals:
            return 0.0, "Pricing script must define a 'calculate_price(...)' function"

        calculate_price = sandbox_locals['calculate_price']

        if not callable(calculate_price):
            return 0.0, "'calculate_price' must be a callable function"

        # Convertir les types des inputs (strings -> int/float/bool)
        coerced_inputs = _coerce_input_types(inputs)
        print(f"[DynamicPricing] Coerced inputs: {coerced_inputs}", flush=True)

        # Exécuter calculate_price avec les inputs comme **kwargs
        # Cela permet de passer les paramètres individuellement
        try:
            # Inspecter la signature pour voir si on doit passer en kwargs ou en dict
            sig = inspect.signature(calculate_price)
            params = list(sig.parameters.keys())

            # Si le seul paramètre est "inputs", passer le dict entier
            if len(params) == 1 and params[0] == "inputs":
                price = calculate_price(coerced_inputs)
            else:
                # Sinon, passer les inputs comme **kwargs
                price = calculate_price(**coerced_inputs)
        except TypeError as e:
            # Si erreur de type (paramètres manquants), essayer avec le dict
            try:
                price = calculate_price(coerced_inputs)
            except Exception as e2:
                tb = traceback.format_exc()
                return 0.0, f"Error executing calculate_price: {e}\nFallback error: {e2}\n{tb}"
        except Exception as e:
            tb = traceback.format_exc()
            return 0.0, f"Error executing calculate_price: {e}\n{tb}"

        # Valider le prix retourné
        if price is None:
            return 0.0, "calculate_price returned None, expected a number"

        try:
            price_float = float(price)
        except (TypeError, ValueError) as e:
            return 0.0, f"calculate_price must return a number, got {type(price).__name__}: {price}"

        # Vérifier les limites
        if price_float < MIN_PRICE_USD:
            price_float = MIN_PRICE_USD
        if price_float > MAX_PRICE_USD:
            return 0.0, f"Price ${price_float} exceeds maximum allowed (${MAX_PRICE_USD})"

        return price_float, None

    except TimeoutError as e:
        return 0.0, str(e)
    except Exception as e:
        return 0.0, f"Unexpected error: {e}"
    finally:
        # Désactiver le timeout
        if hasattr(signal, 'SIGALRM'):
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old_handler)


async def calculate_dynamic_price(
    pricing_code: str,
    inputs: Dict[str, Any],
    pricing_description: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Calcule le prix dynamique pour une exécution.

    Args:
        pricing_code: Le script de pricing
        inputs: Les inputs de la fonction
        pricing_description: Description optionnelle de la méthode

    Returns:
        {
            "price_usd": float,           # Prix calculé en $
            "price_tokens": int,          # Prix en tokens (price_usd * 1_000_000_000 * 1000)
            "pricing_method": str,        # "dynamic"
            "pricing_description": str,   # Description si fournie
            "success": bool,              # True si le calcul a réussi
            "error": str | None,          # Message d'erreur si échec
        }
    """
    price_usd, error = execute_pricing_code(pricing_code, inputs)

    if error:
        return {
            "price_usd": 0.0,
            "price_tokens": 0,
            "pricing_method": "dynamic",
            "pricing_description": pricing_description,
            "success": False,
            "error": error,
        }

    # Conversion en tokens (1$ = 1_000_000 tokens)
    price_tokens = int(Decimal(str(price_usd)) * Decimal("1000000"))

    return {
        "price_usd": price_usd,
        "price_tokens": price_tokens,
        "pricing_method": "dynamic",
        "pricing_description": pricing_description,
        "success": True,
        "error": None,
    }


# Exemple de script de pricing pour référence
# La fonction calculate_price() doit avoir les mêmes paramètres que main()
EXAMPLE_PRICING_SCRIPT_WITH_FILE = '''
def calculate_price(file: dict) -> float:
    """
    Calcule le prix en fonction du fichier PDF.
    La signature est la même que def main(file: dict).

    Args:
        file: Le fichier uploadé (même paramètre que main)

    Returns:
        Le prix en dollars ($)
    """
    file_b64 = file.get("file_b64", "")

    if not file_b64:
        return 0.01  # Prix minimum

    import base64
    import fitz  # PyMuPDF

    # Décoder le PDF et compter les pages
    pdf_bytes = base64.b64decode(file_b64)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    num_pages = len(doc)
    doc.close()

    # 0.001$ par page, minimum 0.01$
    return max(0.01, num_pages * 0.001)
'''

EXAMPLE_PRICING_SCRIPT_WITH_TEXT = '''
def calculate_price(text: str, options: dict = None) -> float:
    """
    Calcule le prix en fonction de la longueur du texte.
    La signature est la même que def main(text: str, options: dict = None).

    Args:
        text: Le texte à traiter
        options: Options optionnelles

    Returns:
        Le prix en dollars ($)
    """
    if not text:
        return 0.01  # Prix minimum

    # Prix basé sur le nombre de caractères
    # 0.00001$ par caractère, minimum 0.01$
    char_count = len(text)
    return max(0.01, char_count * 0.00001)
'''
