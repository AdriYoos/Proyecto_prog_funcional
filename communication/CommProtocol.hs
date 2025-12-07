-- communication/CommProtocol.hs
{-# LANGUAGE DeriveGeneric #-}

module CommProtocol where

import System.Random (mkStdGen)
import Data.Aeson (FromJSON)
import GHC.Generics (Generic)

import GameTypes (Nave(..), GameState(..), SecuenciaAtaques, TipoAtaque)

-- ============================
--   DATA TYPES (JSON PYTHON)
-- ============================

data NaveJSON = NaveJSON
    { saludJSON        :: Int
    , energiaJSON      :: Int
    , nombreJSON       :: String
    , ataquesFijosJSON :: [String]
    } deriving (Show, Generic)
instance FromJSON NaveJSON

data GameStateJSON = GameStateJSON
  { naveHumanoJSON :: NaveJSON
  , naveIAJSON     :: NaveJSON
  } deriving (Show, Generic)
instance FromJSON GameStateJSON

data InputDataJSON = InputDataJSON
  { current_state  :: GameStateJSON
  , player_choices :: SecuenciaAtaques
  } deriving (Show, Generic)
instance FromJSON InputDataJSON

-- =============================
--   CONVERSIONES INTERNAS
-- =============================

stringToAtaque :: String -> TipoAtaque
stringToAtaque = read

naveFromJSON :: NaveJSON -> Nave
naveFromJSON n =
    Nave
        (fromIntegral (saludJSON n))        -- Int → Double
        (fromIntegral (energiaJSON n))      -- Int → Double
        (nombreJSON n)
        (map stringToAtaque (ataquesFijosJSON n)) -- [String] → [TipoAtaque]

gameStateFromJSON :: GameStateJSON -> GameState
gameStateFromJSON g =
    GameState
        (naveFromJSON (naveHumanoJSON g))
        (naveFromJSON (naveIAJSON g))
        (mkStdGen 99999)
