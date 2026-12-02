# Politique de sécurité

## Versions maintenues

| Version | Correctifs de sécurité |
| --- | --- |
| 0.1.x | Oui |
| Antérieures | Non |

AirTracker est un projet personnel maintenu sur le temps libre : les
correctifs sont publiés au mieux, sans délai garanti.

## Signaler une vulnérabilité

Merci de **ne pas ouvrir d'issue publique** pour une faille de sécurité.

Utilisez le signalement privé de GitHub : onglet **Security** du dépôt, puis
**Report a vulnerability**. Indiquez si possible :

- la version ou le commit concerné ;
- les étapes pour reproduire le problème ;
- l'impact estimé (données exposées, action possible sans compte, etc.).

Vous recevrez une réponse dans ce même fil. Une fois le correctif publié, la
faille sera décrite dans un avis de sécurité, en vous créditant si vous le
souhaitez.

## Périmètre

Sont concernés le code de ce dépôt (backend, frontend, configuration Docker et
Nginx) et la configuration par défaut produite par `make up`.

Ne sont pas concernés :

- les services tiers (OpenSky Network, Nominatim, serveurs de tuiles) ;
- une installation exposée sur Internet sans proxy TLS, contrairement aux
  recommandations de [docs/securite.md](docs/securite.md) ;
- les failles qui demandent déjà un accès administrateur ou au fichier `.env`.

Les protections en place, les flux de données et le dernier audit sont
décrits dans [docs/securite.md](docs/securite.md).
