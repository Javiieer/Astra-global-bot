-- =============================================================================
-- config.lua.example - Plantilla para TFS 1.8 (protocolo 8.60), laboratorio aislado
-- =============================================================================
-- COPIAR A config.lua y ajustar valores por entorno antes de usar.
-- ESTE ARCHIVO NO CONTIENE SECRETOS REALES. Los valores de ejemplo son placeholders.
-- No subir config.lua a Git (añadir al .gitignore local).

-- -------------------------------------------------------------------------
-- Red y puerto (loopback únicamente, puertos de ports.json del repo)
-- -------------------------------------------------------------------------
ip = "127.0.0.1"
bindOnlyGlobalAddress = true
loginProtocolPort = 7171
gameProtocolPort = 7172
statusProtocolPort = 7171
adminPort = 7170
adminLocalhostOnly = true
adminPassword = "CAMBIAR_EN_ENTORNO_LOCAL"  -- placeholder: cambiar por contraseña local

-- -------------------------------------------------------------------------
-- Mapa (mapName SIN .otbm al final)
-- -------------------------------------------------------------------------
mapName = "OTMap-ClientID"
mapCacheMode = "auto"
mapCacheDirectory = "data/cache/maps"

-- -------------------------------------------------------------------------
-- Posición de aparición de nuevo personaje (ROOKGAARD)
-- -------------------------------------------------------------------------
newPlayerSpawnPosX = 32097
newPlayerSpawnPosY = 32219
newPlayerSpawnPosZ = 7
newPlayerTownId = 1

-- -------------------------------------------------------------------------
-- Base de datos de laboratorio (MariaDB local, puerto 3307)
-- -------------------------------------------------------------------------
mysqlHost = "127.0.0.1"
mysqlPort = 3307
mysqlUser = "lab_user"
mysqlPass = "CAMBIAR_EN_ENTORNO_LOCAL"  -- placeholder: usar contraseña del lab
mysqlDatabase = "astra_lab"
mysqlSock = ""

-- -------------------------------------------------------------------------
-- Servidor y mundo
-- -------------------------------------------------------------------------
worldType = "pvp"
serverName = "Forgotten Lab"
motd = "Welcome to The Forgotten Server! (laboratorio aislado)"
maxPlayers = 500
rateExp = 1
rateSkill = 1
rateMagic = 1
rateLoot = 2
rateSpawn = 1

-- AstraClient / protocolo 8.60
meleeWeaponSwingMarksEnabled = true
npcSystem = "tfs"
rookgaardOnly = false

-- Otros (ajustar según entorno)
passwordType = "sha1"
houseRentPeriod = "never"
startupDatabaseOptimization = false