# Azure Architect — notes et rappels

Notes de parcours d'Achraf vers le rôle d'architecte IA senior, plateforme et infrastructure.
Objectif de ce fichier : relire rapidement les concepts vus en session pour se rafraîchir la mémoire, puis les pratiquer en TP.

Dernière mise à jour : 22 décembre 2026.

## Cap général

- Horizon : juin 2028, fin prévue de la mission BNP actuelle.
- Priorités : architecture multi-cloud, multi-zone et multi-région, en parallèle de l'IA, des LLM et du monitoring LLM.
- Fondations à ne pas sauter : Terraform, identité des workloads, plateforme Kubernetes.
- Méthode : comprendre le concept, le monter en TP, le tester, le casser, documenter.
- Deux formats de session : vocal pour les concepts, devant l'ordinateur pour la pratique.

## L'ordre de construction d'un architecte Azure

1. **Identité** : qui entre, avec quels droits.
2. **Réseau** : comment les services se parlent, et ce qui est isolé.
3. **Calcul** : AKS, machines virtuelles.
4. **Stockage et données**.
5. **Sécurité** autour de l'ensemble.
6. **Observabilité** : surveiller, alerter, prouver.

## 1. Identité — Microsoft Entra ID

### D'où viennent les utilisateurs ?

- Si l'entreprise a déjà des utilisateurs en LDAP / Active Directory, on les synchronise vers Microsoft Entra ID avec le service de connexion Microsoft, au lieu de recréer les comptes à la main.
- Sinon, création par script, ou déclenchée automatiquement par le logiciel RH de l'entreprise.

### Qui attribue les rôles ?

- On n'assigne pas les rôles personne par personne.
- On met les utilisateurs dans des **groupes**, et c'est le groupe qui porte les droits via Azure RBAC.
- Quand quelqu'un arrive ou change d'équipe, on change son groupe, pas dix assignations de rôles.

### MFA — authentification forte

- Un mot de passe volé ne suffit plus : l'utilisateur valide aussi sur son téléphone.
- Microsoft Authenticator avec correspondance de numéro, pour éviter les validations par réflexe.
- Clé physique FIDO2 pour les administrateurs.

### Conditional Access — accès conditionnel

Des règles du type : **qui** + **quoi** + **dans quel contexte** = **quelle décision**.

- Qui : un groupe d'utilisateurs, par exemple les développeurs ou les administrateurs.
- Quoi : les applications concernées, par exemple le portail Azure.
- Contexte : pays de connexion, appareil conforme ou non, niveau de risque.
- Décision : autoriser avec MFA, exiger un appareil géré, ou bloquer.

Exemple : un développeur se connecte depuis la France sur son poste habituel, tout passe avec le MFA. Le même compte se connecte soudain depuis un pays inhabituel sur un appareil inconnu : blocage ou validation renforcée.

Règles de mise en place :

- Démarrer en mode **report-only** (rapport seul) pour voir qui aurait été bloqué.
- Tester sur un petit groupe pilote, puis appliquer.
- Exclure toujours deux comptes d'urgence **break-glass**, surveillés de très près, pour ne pas se verrouiller dehors.

### PIM — Privileged Identity Management

- Le droit d'administrateur n'est pas permanent, il est **éligible**.
- On l'active pour quelques heures maximum, avec une justification écrite, parfois l'approbation d'un collègue, et le MFA.
- À la fin du délai, le droit se désactive automatiquement.
- Tout est journalisé : qui a activé quoi, quand, et pourquoi.

Différence à retenir :

- **Administrateur permanent** : le droit est toujours actif. Si le compte est compromis, l'attaquant hérite de tous les droits.
- **Administrateur éligible (PIM)** : le droit n'existe que temporairement, pendant une durée précise, avec une trace.

### Vigilance licence

- Conditional Access demande une licence Entra ID **P1**.
- PIM demande une licence Entra ID **P2**.
- Un architecte vérifie la licence avant de promettre le design.

### Points à retenir — identité

1. Le MFA prouve que c'est bien la personne.
2. Conditional Access décide selon le contexte : qui, quoi, d'où, avec quel appareil.
3. PIM fait que le pouvoir d'administrateur n'existe que temporairement, avec une trace.

## 2. Réseau Azure — VNet et sous-réseaux

### Le VNet

- Le **VNet** (Azure Virtual Network) est le réseau virtuel de base, qu'on crée soi-même sur Azure.
- Un VNet par environnement : un pour la prod, un pour le hors-prod / intégration.
- On ne multiplie les VNets que si on a besoin d'isoler fortement.

### Les sous-réseaux

- On découpe l'espace d'adresses du VNet en sous-réseaux, un par type de service :
  - une plage pour les applications,
  - une plage pour les bases de données,
  - une plage pour le stockage.
- En voyant une adresse IP, on sait à quel type de service on parle.

### À quoi ça sert ?

- Poser des règles de sécurité et de routage différentes par zone, avec les **NSG** (Network Security Groups).
- Contrôler qui peut parler à qui. Exemple : les bases de données ne doivent être joignables que depuis les applications, jamais depuis Internet.

### IP dynamique ou fixe ?

- IP dynamique la plupart du temps, pour les applications.
- IP fixe seulement quand il faut une adresse stable : load balancer, serveur DNS.

### Comment on crée tout ça ?

- De manière automatique et reproductible, avec **Terraform** ou un script versionné.
- Pas à la main dans le portail : le code est la preuve et permet de recréer à l'identique.

### Points à retenir — réseau

1. Un VNet par environnement, des sous-réseaux par type de service.
2. Le découpage sert à appliquer des règles de sécurité différentes par zone.
3. Tout se crée en code, de façon reproductible.

## À comprendre ensuite

### Réseau, suite

- [ ] Routage entre sous-réseaux et entre VNets (peering).
- [ ] DNS : comment les services se trouvent par leur nom.
- [ ] Endpoints privés : joindre le stockage ou les bases sans passer par Internet.
- [ ] NSG en détail, avec des exemples de règles.

### Puis, dans l'ordre

- [ ] Calcul : AKS, machines virtuelles, autoscaling.
- [ ] Stockage et données.
- [ ] Sécurité : Azure Policy, Key Vault, Defender.
- [ ] Observabilité : Azure Monitor, Log Analytics, alertes.
- [ ] Multi-zone et multi-région : élasticité, résilience, RTO/RPO.
- [ ] IA : inférence LLM, vLLM, monitoring LLM, coûts.
