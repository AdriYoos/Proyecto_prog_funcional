# communication/CommProtocol.py

import json
import subprocess
import os
import sys
from typing import List, Dict, Any, Optional

# Definimos el nombre del ejecutable de Haskell que compilamos
# [ANTES] HASKELL_EXECUTABLE = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'haskell_logic', 'Main')
# [AHORA] Apunta a la ruta del Cabal: ProyectoBatallaNaves/bin/ProyectoBatallaNaves
HASKELL_EXECUTABLE = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'bin', 'ProyectoBatallaNaves')

def load_initial_state() -> Dict[str, Any]:
    """
    Simula la carga del estado inicial del juego.
    Ahora usa las claves que Aeson genera por defecto.
    """
    return {
        "naveHumano": {"nombre": "Jugador", "salud": 100.0, "energia": 50.0, "ataquesFijos": []}, # Inicialmente vacío
        "naveIA": {"nombre": "IA", "salud": 100.0, "energia": 50.0, "ataquesFijos": []} # Inicialmente vacío
    }


def resolve_turn_with_haskell(current_state: Dict[str, Any], player_choices: List[str]) -> Optional[Dict[str, Any]]:
    """
    RNF03: Llama al backend de Haskell, le envía el estado y las elecciones,
    y recibe el nuevo GameState.
    
    Args:
        current_state: El GameState actual en formato Python dict (JSON).
        player_choices: La lista de 2 ataques elegidos por el jugador (ej: ["RayoLaser", "CampoFuerza"]).
        
    Returns:
        El Nuevo GameState devuelto por Haskell o None si hay un error.
    """
    
    # 1. Preparar la entrada JSON para Haskell
    input_data = {
        "current_state": current_state,
        "player_choices": player_choices
    }
    input_json_str = json.dumps(input_data)
    print(f"DEBUG INPUT TO HASKELL: {input_json_str}", file=sys.stderr) # <-- AÑADE ESTO
    # 2. Ejecutar el ejecutable de Haskell
    try:
        # Llama a Main.hs, pasa el JSON a stdin, y captura stdout.
        result = subprocess.run(
            [HASKELL_EXECUTABLE],
            input=input_json_str,
            capture_output=True,
            text=True,
            check=True  # Lanza CalledProcessError si Haskell sale con error
        )
        
        # 3. Procesar la salida (el Nuevo GameState en JSON)
        output_json_str = result.stdout.strip()
        
        if not output_json_str:
            print("ERROR: Haskell no devolvió datos en stdout.")
            print(f"Stderr de Haskell: {result.stderr}")
            return None

        # Deserializar el JSON del nuevo estado
        new_state = json.loads(output_json_str)
        return new_state

    except subprocess.CalledProcessError as e:
        print(f"Error al ejecutar Haskell. Código de retorno: {e.returncode}")
        print(f"Stderr: {e.stderr}")
        print(f"Stdout (Posible error de JSON): {e.stdout}")
        return None
    except FileNotFoundError:
        print(f"Error: El ejecutable de Haskell no fue encontrado en {HASKELL_EXECUTABLE}. ¿Compilaste Main.hs?")
        return None
    except json.JSONDecodeError:
        print(f"Error: Haskell devolvió JSON inválido o incompleto.")
        print(f"Salida cruda recibida: {output_json_str}")
        return None

