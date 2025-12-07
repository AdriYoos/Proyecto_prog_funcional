# python_gui/ui_elements.py
import tkinter as tk
from tkinter import ttk
from typing import Optional, Dict, Any, List, Tuple
from ui_config import ATTACK_VIS

# Texto de reglas (se muestra en RulesWindow)
ATTACK_RULES = (
    "REGLAS DEL JUEGO\n\n"
    "⚙️ 1. Configuración del Arsenal\n"
    "• Eliges 2 ataques iniciales. El sistema completa tu arsenal a 5 ataques:\n"
    " (3 Ofensivos - OFE / 2 Defensivos - DEF).\n\n"
    "⚡ 2. Gestión de Energía (EN) por Turno\n"
    "• Cada ataque tiene un Costo de Energía (EN).\n"
    "• La ejecución se basa en el Costo Total de los 2 ataques seleccionados:\n"
    " - Éxito Total: Si el EN cubre el costo de ambos, los 2 ataques se ejecutan.\n"
    " - Fallo Parcial/Total: Si el EN es insuficiente, uno o ambos ataques fallan.\n"
    " - Compensación: Si un ataque falla por energía, tu nave recibe una Recarga Forzada de 20 EN (CargaEnergia).\n\n"
    "💥 3. Intercambio de Fuego (Orden Alternado)\n"
    "• Ambos jugadores eligen 2 acciones por turno. El combate se resuelve en dos Slots, alternando el atacante inicial:\n"
    " - Slot 1 (Tu Iniciativa): Tú atacas primero, luego la IA.\n"
    " - Slot 2 (Iniciativa IA): La IA ataca primero, luego tú.\n"
    "• El estado de la nave (HP y EN) se actualiza tras cada uno de los cuatro intercambios.\n\n"
    "🛡️ 4. Matriz de Reducción de Daño\n"
    "• El daño ofensivo puede reducirse si el oponente usa una defensa adecuada en el mismo Slot.\n"
    "• **Nivel A (Máxima Reducción - 25% de Daño):**\n\n"
    "   RayoLaser <-> CampoFuerza\n"
    "   MisilPlasma <-> ContramedidaEMP\n"
    "   PulsoIones <-> ContramedidaEMP\n"
    "   MinaExplosiva <-> BombaHumo\n"
    "   DrenajeEscudo <-> ReparacionRapida\n\n"
    "• Nivel B: Otras coberturas generales reducen el daño al 50%.\n"
    "• Nivel C: Sin interacción (100% daño).\n\n"
    "🏆 5. Condiciones de Victoria\n"
    "• Gana quien reduzca la Salud (HP) del oponente a 0 o menos."
)

class RulesWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Reglas del Juego")
        self.geometry("600x650")
        self.resizable(False, False)
        self.grab_set()  # modal
        self.style = ttk.Style(self)
        self.style.configure("Rules.TLabel", font=("Consolas", 10))

        text_widget = tk.Text(self, wrap="word", font=("Consolas", 11), padx=10, pady=10)
        text_widget.pack(fill="both", expand=True)
        text_widget.insert(tk.END, ATTACK_RULES)
        text_widget.config(state=tk.DISABLED)

        close_button = ttk.Button(self, text="Cerrar", command=self.destroy)
        close_button.pack(pady=10)

class BattleLog(ttk.Frame):
    """Componente simple para mostrar el log con color y auto-scroll."""
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.log_text = tk.Text(self, height=10, state=tk.DISABLED, wrap="word",
                                font=("Consolas", 10), bg="#111111", fg="#FFFFFF", padx=6, pady=6)
        self.log_text.pack(fill="both", expand=True)

    def log_message(self, message: str, color: Optional[str] = None):
        self.log_text.config(state=tk.NORMAL)
        tag_name = None
        if color:
            tag_name = f"color_{color}"
            if not tag_name in self.log_text.tag_names():
                self.log_text.tag_config(tag_name, foreground=color)
        self.log_text.insert(tk.END, message + "\n", tag_name)
        self.log_text.config(state=tk.DISABLED)
        self.log_text.see(tk.END)

    def clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)

    def display_exchange(self, turn: int, human_actions: List[Tuple[str, bool]], ia_actions: List[Tuple[str, bool]]):
        """
        Recibe listas de tuplas: (attackName, executed_bool)
        y muestra la secuencia S1 (H->I, I->H), S2 (I->H, H->I).
        """
        self.log_message(f"--- TURNO {turn} INICIADO ---", "#FFB84D")
        sequence = [
            ("Jugador", human_actions[0], ia_actions[0], 1),
            ("IA", ia_actions[0], human_actions[0], 1),
            ("IA", ia_actions[1], human_actions[1], 2),
            ("Jugador", human_actions[1], ia_actions[1], 2),
        ]
        for origin_name, (atk_name, success), (op_atk, op_success), slot in sequence:
            atk_label = ATTACK_VIS.get(atk_name, {}).get("label", atk_name)
            atk_color = ATTACK_VIS.get(atk_name, {}).get("color", "#FFFFFF")
            target = "IA" if origin_name == "Jugador" else "Jugador"
            if success:
                msg = f"[S{slot}] {origin_name} >> {target} | ATK: {atk_label} (Éxito)"
                self.log_message(msg, atk_color)
            else:
                msg = f"[S{slot}] {origin_name} >> {target} | ATK: {atk_label} (Fallo: EN insuficiente)"
                self.log_message(msg, "#FF5555")
        self.log_message(f"--- FIN TURNO {turn} ---", "#FFB84D")
