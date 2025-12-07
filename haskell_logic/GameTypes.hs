{-# LANGUAGE DeriveGeneric #-} 
{-# LANGUAGE OverloadedStrings #-} -- <-- ¡CORRECCIÓN CLAVE! Permite usar String como Key

module GameTypes where

import System.Random (StdGen)
import Data.Aeson 
    ( ToJSON(..), FromJSON(..), 
      object, (.=), (.:), withObject )
import GHC.Generics (Generic)
import Data.List (find)
import Data.List (foldl')
import System.Random (StdGen, mkStdGen)

-- | Tipos de Ataque
data TipoAtaque
    = RayoLaser      -- O-1
    | MisilPlasma    -- O-2
    | PulsoIones     -- O-3
    | MinaExplosiva  -- O-4
    | DrenajeEscudo  -- D-5
    | CampoFuerza    -- D-6
    | ContramedidaEMP -- D-7
    | BombaHumo      -- D-8
    | ReparacionRapida -- D-9
    | Sobrecarga     -- O-10
    | CargaEnergia   -- Acción por defecto si no hay energía
    deriving (Show, Read, Eq, Enum, Bounded, Generic) -- Añadimos Generic

type Ataque = TipoAtaque
type SecuenciaAtaques = [Ataque]

-- Implementación de ToJSON/FromJSON para Ataque (derivación automática)
instance ToJSON TipoAtaque
instance FromJSON TipoAtaque

-- | Clasificación de Ataques (Para la Regla 3 OFE / 2 DEF)
data ClaseAtaque = Ofensivo | Defensivo deriving (Show, Eq)

clasificarAtaque :: Ataque -> ClaseAtaque
clasificarAtaque a
    | a `elem` [RayoLaser, MisilPlasma, PulsoIones, MinaExplosiva, Sobrecarga] = Ofensivo
    | otherwise = Defensivo -- Incluye todos los demás (DEF y CargaEnergia)

-- | Datos de la Nave (RF01)
data Nave = Nave
    { salud      :: Double
    , energia    :: Double
    , nombre     :: String
    , ataquesFijos :: SecuenciaAtaques -- ¡Lista de 5 Ataques Fijos!
    } deriving (Show, Eq, Generic) 

-- Serialización automática para Nave (usa los nombres de campo por defecto)
instance ToJSON Nave
instance FromJSON Nave


-- | Estado Completo del Juego (Inmutable)
data GameState = GameState
    { naveHumano  :: Nave
    , naveIA      :: Nave
    , generador   :: StdGen -- Necesario para la aleatoriedad, se ignora en JSON
    } deriving (Show, Eq, Generic) 

-- | Constantes del juego
maxSalud :: Double
maxSalud = 100.0

maxEnergia :: Double
maxEnergia = 50.0

-- Inicialización de una Nave base
initialShip :: String -> Nave
initialShip n = Nave
    { salud = maxSalud
    , energia = maxEnergia
    , nombre = n
    , ataquesFijos = [] -- Se llena en la fase de setup
    }

-- Inicialización del Estado del Juego (antes de la fase de setup)
initialState :: GameState
initialState = GameState
    { naveHumano = initialShip "Jugador"
    , naveIA     = initialShip "IA"
    -- Usaremos un generador dummy (que Main.hs debe inicializar)
    , generador  = mkStdGen 12345 
    }

-- Lista de todos los 10 ataques disponibles
todosLosAtaques :: [Ataque]
todosLosAtaques = [RayoLaser .. Sobrecarga]


-- --- Serialización/Deserialización Manual para GameState ---
-- Esto es necesario para manejar el campo 'generador' (StdGen) que no se puede enviar a Python.

-- Serialización (Output JSON): Solo envía naveHumano y naveIA
instance ToJSON GameState where
    toJSON gs = object
        [ "naveHumano" .= naveHumano gs
        , "naveIA"     .= naveIA gs
        ]

-- Deserialización (Input JSON): Carga naveHumano y naveIA y usa un generador dummy
instance FromJSON GameState where
    parseJSON = withObject "GameState" $ \v -> GameState
        <$> v .: "naveHumano"
        <*> v .: "naveIA"
        <*> pure (mkStdGen 12345)