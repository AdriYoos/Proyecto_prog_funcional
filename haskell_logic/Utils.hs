-- haskell_logic/Utils.hs (VERSION CORRECTA para generar N índices)

module Utils where

import GameTypes
import System.Random (StdGen, randomR) -- Usamos randomR (singular)
import Data.List (nub, (\\))

-- Función auxiliar para generar N valores con un generador mutable
generarNIndices :: Int -> (Int, Int) -> StdGen -> ([Int], StdGen)
generarNIndices 0 _ gen = ([], gen)
generarNIndices n range gen = 
    let 
        (idx, gen1) = randomR range gen -- Genera 1 valor y actualiza el generador
        (restIndices, gen2) = generarNIndices (n-1) range gen1 -- Recursión
    in
        (idx : restIndices, gen2)

-- | Genera una lista de ataques aleatorios de un pool sin repeticiones.
generarAtaquesAleatorios :: Int -> [Ataque] -> GameState -> ([Ataque], GameState)
generarAtaquesAleatorios n pool state = (take n randomAttacks, newState)
    where
        poolSize = length pool - 1
        (indices, newGen) = generarNIndices (n * 2) (0, poolSize) (generador state) -- Generamos un exceso para luego usar nub
        randomAttacks = nub [pool !! i | i <- indices]
        newState = state { generador = newGen }

-- | Genera una secuencia de 2 acciones para el turno de la IA
generarSecuenciaIA :: Nave -> GameState -> (SecuenciaAtaques, GameState)
generarSecuenciaIA nave state = (take 2 randomChoices, newState)
    where
        ataques = ataquesFijos nave
        poolSize = length ataques - 1
        -- Solo necesitamos 2 índices (no necesariamente únicos en esta fase)
        (indices, newGen) = generarNIndices 2 (0, poolSize) (generador state) 
        randomChoices = [ataques !! i | i <- indices]
        newState = state { generador = newGen }