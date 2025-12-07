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

-- aplica efecto (solo si exito == True)
aplicarEfectoAtaque :: Ataque -> Bool -> Nave -> Nave
aplicarEfectoAtaque _ False defensor = defensor
aplicarEfectoAtaque a True defensor = case a of
    RayoLaser      -> defensor { salud = max 0 (salud defensor - 20) }
    MisilPlasma    -> defensor { salud = max 0 (salud defensor - 20) }
    PulsoIones     -> defensor { salud = max 0 (salud defensor - 25) }
    MinaExplosiva  -> defensor { salud = max 0 (salud defensor - 15) }
    Sobrecarga     -> defensor { salud = max 0 (salud defensor - 30) }
    -- defensivos / utilitarios no dañan al defensor aquí
    _              -> defensor

-- Función auxiliar (solo para ofensivos/defensivos)
ataqueExitoso :: Ataque -> Double -> Bool
ataqueExitoso CargaEnergia _ = True
ataqueExitoso atk energiaActual = energiaActual >= costoEnergia atk


-- | RNF10: Evalúa el costo total del turno (2 ataques) y gestiona la energía.
-- Esta función ahora usa lógica de costo total, NO secuencial.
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
            -- CASO 1: AMBOS ATAQUES EXITOSOS (Se paga el costo total)
            then 
                let nuevaE = max 0 (e - totalCosto)
                    naveG = nave { energia = nuevaE }
                in (naveG, [(atk1, True), (atk2, True)])

        else if e >= c1
            -- CASO 2: SOLO ALCANZA PARA EL PRIMER ATAQUE (El segundo falla y recarga)
            then 
                let e_after1 = max 0 (e - c1)
                    -- El segundo ataque falla y activa una recarga forzada
                    e_after_recharge = min maxE (e_after1 + recarga)
                    naveG = nave { energia = e_after_recharge }
                in (naveG, [(atk1, True), (atk2, False)])

        else 
            -- CASO 3: NINGÚN ATAQUE EXITOSO (Ambos fallan y se aplica la recarga)
            -- Se asume un consumo de energía de 0 y una recarga forzada (una vez por turno de fallo total)
            let 
                -- La energía es consumida (va a 0), y luego se aplica la recarga
                nuevaE = min maxE (0.0 + recarga) 
                naveG = nave { energia = nuevaE }
            in (naveG, [(atk1, False), (atk2, False)])

aplicarGestionEnergia nave _ = (nave, []) -- Manejo de caso borde (secuencia vacía o tamaño incorrecto)

-- El resto de las funciones (ataqueExitoso, aplicarEfectoAtaque) permanecen iguales.