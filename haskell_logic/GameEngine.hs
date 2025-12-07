-- haskell_logic/GameEngine.hs

module GameEngine where

import GameTypes
import AttackLogic
import Data.List (foldl')

-- | RNF04: Calcula el multiplicador de daño basado en la matriz (0.25, 0.50 o 1.0).
obtenerMultiplicador :: Ataque -> Ataque -> Double
obtenerMultiplicador ataqueA defensaD = 
    case (ataqueA, defensaD) of
        -- Nivel A (Contrario Directo) -> 75% de Reducción (25% efectivo = 0.25)
        (RayoLaser, CampoFuerza)      -> 0.25
        (MisilPlasma, ContramedidaEMP) -> 0.25
        (PulsoIones, ContramedidaEMP)  -> 0.25
        (MinaExplosiva, BombaHumo)     -> 0.25
        (DrenajeEscudo, ReparacionRapida) -> 0.25
        
        -- Nivel B (Cobertura General) -> 50%-75% de Reducción (50% efectivo = 0.50)
        (RayoLaser, BombaHumo)        -> 0.50
        (MisilPlasma, ReparacionRapida) -> 0.50
        (PulsoIones, CampoFuerza)      -> 0.50
        (MinaExplosiva, ReparacionRapida) -> 0.50
        (DrenajeEscudo, Sobrecarga)    -> 0.50

        -- Nivel C (Sin Interacción) -> 0% de Reducción (100% efectivo = 1.0)
        _ -> 1.0


-- | Maneja efectos secundarios de la defensa. El daño (reducción) ya se calcula en resolverSlot.
interactuarDefensa :: Ataque -> Bool -> Nave -> Ataque -> Nave -> (Nave, Nave)
interactuarDefensa _ False atacante _ defensor = (atacante, defensor) -- Ataque fallido
interactuarDefensa ataqueA True atacante defensaD defensor =
  case defensaD of
    CampoFuerza ->
      -- Efecto secundario: aplica un pequeño escudo (+15 HP) si el ataque fue ofensivo
      if clasificarAtaque ataqueA == Ofensivo
        then (atacante, defensor { salud = min maxSalud (salud defensor + 15) })
        else (atacante, defensor)
    
    DrenajeEscudo ->
      -- DrenajeEscudo: Restaura HP al atacante y drena HP del defensor (máx 10)
      let hpDrenado = min 10 (salud defensor)
      in (atacante { salud = min maxSalud (salud atacante + hpDrenado) }
         ,defensor { salud = max 0 (salud defensor - hpDrenado) })
    
    ReparacionRapida ->
      -- Efecto secundario: si se usa ReparacionRapida como defensa:
      (atacante, defensor { salud = min maxSalud (salud defensor + 10.0) })
    
    _ -> (atacante, defensor)


-- | RNF03: Resuelve una sola interacción ataque-defensa (un slot). (UNIDIRECTIONAL: Atacante -> Defensor)
resolverSlot :: (Ataque, Bool) -> (Ataque, Bool) -> Nave -> Nave -> (Nave, Nave)
resolverSlot (atkA, exA) (atkD, exD) atacante defensor =
  let
      -- 1. Calcular el daño reducido
      baseDano = obtenerDanoBase atkA
      multiplicador = obtenerMultiplicador atkA atkD
      -- El daño final es 0.0 si el ataque no tuvo éxito (exA == False) o no es ofensivo
      danoFinal = if exA && clasificarAtaque atkA == Ofensivo
                  then baseDano * multiplicador
                  else 0.0
      
      -- 2. Aplicar el daño final al defensor (DEFENSOR' con daño)
      defensor' = aplicarEfectoAtaque atkA exA defensor danoFinal
      
      -- 3. Aplicar la lógica de interacción defensa/ataque (solo efectos secundarios)
      (atacante', defensor'') = interactuarDefensa atkA exA atacante atkD defensor'
      
  in 
      (atacante', defensor'')


-- | Slot 1: Intercambio bidireccional (Orden estándar: H -> I, luego I -> H).
resolverExchange :: (Ataque, Bool) -> (Ataque, Bool) -> Nave -> Nave -> (Nave, Nave)
resolverExchange (atkH, exH) (atkI, exI) naveH naveI =
    let 
        -- 1. Humano ataca a la IA (H -> I)
        (naveH_s1, naveI_s1) = resolverSlot (atkH, exH) (atkI, exI) naveH naveI
    
        -- 2. IA ataca al Humano (I -> H)
        (naveI_s2, naveH_s2) = resolverSlot (atkI, exI) (atkH, exH) naveI_s1 naveH_s1
    in 
        -- Retornar el resultado en el orden estándar (NaveH, NaveI)
        (naveH_s2, naveI_s2)


-- | NUEVA FUNCIÓN: Slot 2: Intercambio bidireccional (Orden invertido: I -> H, luego H -> I).
resolverExchangeReversed :: (Ataque, Bool) -> (Ataque, Bool) -> Nave -> Nave -> (Nave, Nave)
resolverExchangeReversed (atkH, exH) (atkI, exI) naveH naveI =
    let 
        -- 1. IA ataca al Humano (I -> H)
        (naveI_s1, naveH_s1) = resolverSlot (atkI, exI) (atkH, exH) naveI naveH
    
        -- 2. Humano ataca a la IA (H -> I)
        (naveH_s2, naveI_s2) = resolverSlot (atkH, exH) (atkI, exI) naveH_s1 naveI_s1

    in 
        -- Retornar el resultado en el orden estándar (NaveH, NaveI)
        (naveH_s2, naveI_s2)


-- resolverTurno: Modificado para alternar el orden en los slots.
resolverTurno :: [(Ataque, Bool)] -> [(Ataque, Bool)] -> GameState -> GameState
resolverTurno jSeq iaSeq state =
  let naveH0 = naveHumano state
      naveI0 = naveIA state

      -- Slot 1: H -> I, luego I -> H (Usando orden estándar)
      (naveH_s1, naveI_s1) = resolverExchange (head jSeq) (head iaSeq) naveH0 naveI0
      
      -- Slot 2: I -> H, luego H -> I (Usando orden invertido)
      (naveH_s2, naveI_s2) = resolverExchangeReversed (jSeq !! 1) (iaSeq !! 1) naveH_s1 naveI_s1
      
  in state { naveHumano = naveH_s2, naveIA = naveI_s2 }