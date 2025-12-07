{-# LANGUAGE DeriveGeneric #-}
{-# LANGUAGE OverloadedStrings #-}

module Main where

import System.Environment (getArgs)
import System.Random (newStdGen, randomRs)
import Data.List (nub, (\\))
import Data.Aeson (encode, decode, ToJSON, FromJSON, object, (.=))
import qualified Data.ByteString.Lazy.Char8 as BSL
import Control.Monad (replicateM)
import GHC.Generics (Generic)

import GameTypes
import GameEngine (resolverTurno)
import AttackLogic (aplicarGestionEnergia)
import Utils (generarAtaquesAleatorios, generarSecuenciaIA)

-- | Estructura de salida detallada para el turno de combate
data TurnResult = TurnResult
    { newState :: GameState
    , humanActions :: [(Ataque, Bool)] -- Secuencia de Jugador con éxito/fallo
    , iaActions    :: [(Ataque, Bool)] -- Secuencia de IA con éxito/fallo
    } deriving (Show, Generic)
instance ToJSON TurnResult

-- --- FUNCIÓN CLAVE: FIJACIÓN DE ATAQUES (3 OFE / 2 DEF) ---

fijarArsenal :: [Ataque] -> GameState -> (SecuenciaAtaques, GameState)
fijarArsenal elegidos state = (finalArsenal, newState)
    where
        -- 1. Clasificar elegidos
        ofElegidos = filter ((==Ofensivo) . clasificarAtaque) elegidos
        defElegidos = filter ((==Defensivo) . clasificarAtaque) elegidos

        -- 2. Determinar cuántos faltan
        faltaOfe = 3 - length ofElegidos
        faltaDef = 2 - length defElegidos

        todosOfe = filter ((==Ofensivo) . clasificarAtaque) todosLosAtaques
        todosDef = filter ((==Defensivo) . clasificarAtaque) todosLosAtaques

        -- 3. Definir pools de ataques no elegidos
        elegidosNames = map show elegidos
        poolOfe = [a | a <- todosOfe, not (show a `elem` elegidosNames)]
        poolDef = [a | a <- todosDef, not (show a `elem` elegidosNames)]
        
        -- 4. Generar faltantes
        (randomOfe, state1) = generarAtaquesAleatorios faltaOfe poolOfe state
        (randomDef, state2) = generarAtaquesAleatorios faltaDef poolDef state1

        -- 5. Combinar
        finalArsenal = elegidos ++ randomOfe ++ randomDef
        newState = state2

-- | FUNCIÓN CLAVE: RESOLUCIÓN DE TURNO DE COMBATE
-- Ahora devuelve un TurnResult que incluye las acciones ejecutadas.
ejecutarTurno :: GameState -> SecuenciaAtaques -> TurnResult
ejecutarTurno currentState player_choices =
    let 
        -- 1. Gestión de Energía del Jugador
        (naveH_g, jSeq) = aplicarGestionEnergia (naveHumano currentState) player_choices
        
        -- 2. Generación y Gestión de Energía de la IA
        (iaChoices, state1) = generarSecuenciaIA (naveIA currentState) currentState
        (naveI_g, iaSeq) = aplicarGestionEnergia (naveIA state1) iaChoices
        
        -- 3. Resolver Turno (combate)
        -- Usamos el estado actualizado de energía para el combate
        stateCombat = state1 { naveHumano = naveH_g, naveIA = naveI_g }
        finalState = resolverTurno jSeq iaSeq stateCombat
    in
        -- Devolvemos el resultado detallado
        TurnResult { newState = finalState, humanActions = jSeq, iaActions = iaSeq }


-- | Estructura de la entrada JSON (de Python)
data InputData = InputData
    { current_state :: GameState
    , player_choices :: SecuenciaAtaques -- Lista de 2 Ataques Elegidos
    } deriving (Show, Generic)

instance ToJSON InputData
instance FromJSON InputData

-- | Lógica principal (manejo de argumentos)
main :: IO ()
main = do
    input_bs <- BSL.getContents
    let decoded_input = decode input_bs :: Maybe InputData
    gen <- newStdGen

    case decoded_input of
        Nothing -> BSL.putStrLn (encode $ object ["error" .= ("Invalid JSON input" :: String)])
        Just input -> do
            let decoded_state = current_state input
            let player_input_actions = player_choices input
            let stateWithGen = decoded_state { generador = gen }

            if null (ataquesFijos (naveHumano decoded_state))
                then do
                    -- FASE DE SETUP (Arsenal no fijado)
                    let (jArsenal, state1) = fijarArsenal player_input_actions stateWithGen
                    let (iArsenal, state2) = fijarArsenal [] state1
                    
                    let initialH = (naveHumano decoded_state) { ataquesFijos = jArsenal, salud = maxSalud, energia = maxEnergia }
                    let initialI = (naveIA decoded_state)     { ataquesFijos = iArsenal, salud = maxSalud, energia = maxEnergia }
                    let readyState = state2 { naveHumano = initialH, naveIA = initialI }
                    
                    -- Devolvemos el GameState inicial para el combate
                    BSL.putStrLn (encode readyState)
                    
                else do
                    -- FASE DE COMBATE (Turno N > 0)
                    let result = ejecutarTurno decoded_state player_input_actions
                    -- Devolvemos el TurnResult completo
                    BSL.putStrLn (encode result)