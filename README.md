# Focusrite Scarlett pour Home Assistant (non officiel)

<p align="center"><img src="custom_components/focusrite_scarlett/brand/logo@2x.png" alt="Logo" width="480"></p>

Pilote depuis Home Assistant une interface Focusrite branchée en USB au serveur.
Projet indépendant, sans lien avec Focusrite. Il ne fait pas tourner Focusrite Control 2 :
il utilise les pilotes ALSA de Linux.

**État : version 0.1, pas encore testée sur du matériel réel.**

## Prérequis

- Home Assistant 2025.2 ou plus récent, avec accès à `/dev/snd` (Home Assistant OS).
- Noyau Linux 6.8+ pour les Scarlett Solo, 2i2 et 4i4 de 4e génération,
  6.14+ pour les 16i16, 18i16 et 18i20 (avec `fcp-support`, absent de HAOS : non pris en charge).
- Firmware à jour (via Focusrite Control 2 sur un PC).

## Proxmox

Machine virtuelle HA > Hardware > Add > USB Device > Use USB Vendor/Device ID,
choisir la Focusrite (`1235:xxxx`), puis redémarrer la VM.

## Installation

HACS > menu > Custom repositories > `https://github.com/gmarret44/ha-focusrite-scarlett`, type Integration.
Redémarrer, puis Paramètres > Appareils et services > Ajouter > Focusrite Scarlett.

## Entités

Une entité par réglage exposé par le pilote : interrupteurs, listes, curseurs (en dB
quand disponible) et capteurs. Les réglages disponibles dépendent du modèle.
Le mixage et le routage sont désactivés par défaut. Les vumètres ne sont pas exposés.

## Exemple

```yaml
action: switch.toggle
target:
  entity_id: switch.VOTRE_ENTITE
```

## Licence

MIT
