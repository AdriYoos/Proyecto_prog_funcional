-- haskell_logic/GameEngine.hs

module GameEngine where

import GameTypes
import AttackLogic

-- interactuarDefensa: comportamiento especial de defensas
-- ataqueA = ataque ofensivo; exitoAtaque indica si el ofensivo tuvo éxito
-- atacante = la nave que atacó; defensaD = ataque elegido por defensor (se usa como "defensa")
-- defensor = la nave que recibió inicialmente el ataque
interactuarDefensa :: Ataque -> Bool -> Nave -> Ataque -> Nave -> (Nave, Nave)
interactuarDefensa _ False atacante _ defensor = (atacante, defensor)
interactuarDefensa ataqueA True atacante defensaD defensor =
  case defensaD of
    CampoFuerza ->
      -- CampoFuerza: Si el ataque es ofensivo, aplica un pequeño escudo (+15 HP)
      if clasificarAtaque ataqueA == Ofensivo
        then (atacante, defensor { salud = min maxSalud (salud defensor + 15) })
        else (atacante, defensor)
    DrenajeEscudo ->
      -- DrenajeEscudo: Restaura HP al atacante y drena HP del defensor (máx 10)
      let hpDrenado = min 10 (salud defensor)
      in (atacante { salud = min maxSalud (salud atacante + hpDrenado) }
         ,defensor { salud = max 0 (salud defensor - hpDrenado) })
    -- Añadir lógica para ReparacionRapida si no está en aplicarEfectoAtaque
    -- ReparacionRapida -> (atacante, defensor { salud = min maxSalud (salud defensor + 20) }) 
    _ -> (atacante, defensor)


-- resolverSlot ahora recibe (atkH, exH) y (atkI, exI) y aplica:
resolverSlot :: (Ataque, Bool) -> (Ataque, Bool) -> Nave -> Nave -> (Nave, Nave)
resolverSlot (atkH, exH) (atkI, exI) naveH naveI =
  -- Slot 1: Humano ataca a la IA
  let 
      -- 1a) Aplicar daño base. Si exH es False, defensorI_afterAtk == naveI.
      defensorI_afterAtk = aplicarEfectoAtaque atkH exH naveI
      -- 1b) Aplicar interacciones defensivas. La guarda en interactuarDefensa asegura que solo procede si exH es True.
      (naveH_after1, naveI_after1) = interactuarDefensa atkH exH naveH atkI defensorI_afterAtk

      -- Slot 2: IA ataca al Humano (usa el estado post-Slot 1)
      -- 2a) Aplicar daño base. Si exI es False, defensorH_afterAtk == naveH_after1.
      defensorH_afterAtk = aplicarEfectoAtaque atkI exI naveH_after1
      -- 2b) Aplicar interacciones defensivas. La guarda en interactuarDefensa asegura que solo procede si exI es True.
      (naveI_after2, naveH_after2) = interactuarDefensa atkI exI naveI_after1 atkH defensorH_afterAtk
  in (naveH_after2, naveI_after2)
  
-- resolverTurno: recibe secuencias de pares (Ataque, Bool) para humano e IA
resolverTurno :: [(Ataque, Bool)] -> [(Ataque, Bool)] -> GameState -> GameState
resolverTurno jSeq iaSeq state =
  let naveH0 = naveHumano state
      naveI0 = naveIA state

      -- Suponemos longitud 2 para cada secuencia (2 slots)
      (h1, i1) = resolverSlot (jSeq !! 0) (iaSeq !! 0) naveH0 naveI0
      (h2, i2) = resolverSlot (jSeq !! 1) (iaSeq !! 1) h1 i1
  in state { naveHumano = h2, naveIA = i2 }
