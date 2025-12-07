-- haskell_logic/AttackLogic.hs

module AttackLogic where

import GameTypes
import Data.List (foldl')
import Data.Maybe (isNothing)

-- costos
costoEnergia :: Ataque -> Double
costoEnergia RayoLaser      = 15.0
costoEnergia MisilPlasma    = 10.0
costoEnergia PulsoIones     = 12.0
costoEnergia MinaExplosiva  = 11.0
costoEnergia Sobrecarga     = 20.0
costoEnergia DrenajeEscudo  = 14.0
costoEnergia CampoFuerza    = 15.0
costoEnergia ContramedidaEMP= 12.0
costoEnergia BombaHumo      = 9.0
costoEnergia ReparacionRapida=10.0
costoEnergia CargaEnergia   = -20.0 -- Recarga 20.0 (negativo)

-- | NUEVA FUNCIÓN: Obtiene el valor de daño base de un ataque (sin reducciones).
obtenerDanoBase :: Ataque -> Double
obtenerDanoBase RayoLaser      = 20.0
obtenerDanoBase MisilPlasma    = 20.0
obtenerDanoBase PulsoIones     = 25.0
obtenerDanoBase MinaExplosiva  = 15.0
obtenerDanoBase Sobrecarga     = 30.0
obtenerDanoBase _              = 0.0 -- Los demás no hacen daño base

-- | NUEVA FIRMA: aplica efecto usando el danoFinal calculado en GameEngine
aplicarEfectoAtaque :: Ataque -> Bool -> Nave -> Double -> Nave
aplicarEfectoAtaque _ False defensor _ = defensor
aplicarEfectoAtaque a True defensor danoFinal = case a of
    -- Los ofensivos usan el danoFinal calculado
    RayoLaser      -> defensor { salud = max 0 (salud defensor - danoFinal) }
    MisilPlasma    -> defensor { salud = max 0 (salud defensor - danoFinal) }
    PulsoIones     -> defensor { salud = max 0 (salud defensor - danoFinal) }
    MinaExplosiva  -> defensor { salud = max 0 (salud defensor - danoFinal) }
    Sobrecarga     -> defensor { salud = max 0 (salud defensor - danoFinal) }
    -- defensivos / utilitarios no dañan al defensor aquí (danoFinal debe ser 0.0 si es defensivo)
    _              -> defensor

-- Determina si hay energía suficiente o si es CargaEnergia (siempre exitosa)
ataqueExitoso :: Ataque -> Double -> Bool
ataqueExitoso CargaEnergia _ = True
ataqueExitoso atk energiaActual = energiaActual >= costoEnergia atk


-- | RNF10: Evalúa el costo total del turno (2 ataques) y gestiona la energía. (Lógica de Costo Total)
aplicarGestionEnergia :: Nave -> SecuenciaAtaques -> (Nave, [(Ataque, Bool)])
aplicarGestionEnergia nave [atk1, atk2] =
    let 
        e = energia nave
        c1 = costoEnergia atk1
        c2 = costoEnergia atk2
        totalCosto = c1 + c2
        recarga = abs (costoEnergia CargaEnergia) -- 20.0
        maxE = maxEnergia
    in
        if e >= totalCosto
            -- CASO 1: AMBOS ATAQUES EXITOSOS
            then 
                let nuevaE = max 0 (e - totalCosto)
                    naveG = nave { energia = nuevaE }
                in (naveG, [(atk1, True), (atk2, True)])

        else if e >= c1
            -- CASO 2: SOLO ALCANZA PARA EL PRIMER ATAQUE
            then 
                let e_after1 = max 0 (e - c1)
                    e_after_recharge = min maxE (e_after1 + recarga)
                    naveG = nave { energia = e_after_recharge }
                in (naveG, [(atk1, True), (atk2, False)])

        else 
            -- CASO 3: NINGÚN ATAQUE EXITOSO
            let 
                nuevaE = min maxE (0.0 + recarga) 
                naveG = nave { energia = nuevaE }
            in (naveG, [(atk1, False), (atk2, False)])

aplicarGestionEnergia nave _ = (nave, [])