# **Cahier des Charges**

**Online Booking Management**

Client : Rossignol Karaoke   
Lomé, Togo

# 

# **1\. Contexte et Objectifs**

## **1.1 Présentation du projet**

Rossignol Karaoke souhaite mettre en place un système de réservation en ligne pour ses salles de karaoké privatives. L'établissement propose trois salles distinctes selon la capacité d'accueil et dispose également d'un service de bar et restauration.

## **1.2 Objectifs**

* Permettre aux clients de réserver une salle en ligne 24h/24  
* Réduire la charge de travail téléphonique du personnel  
* Améliorer l'expérience client avec un processus de réservation fluide  
* Centraliser la gestion des réservations  
* Optimiser le taux d'occupation des salles

# **2\. Périmètre Fonctionnel**

## **2.1 Salles disponibles (configuration actuelle)**

| Salle | Capacité | Équipements | Tarif/heure |
| ----- | ----- | ----- | ----- |
| Salle De Bain | 1 à 6 pers. | 2 micros, 1 TV, 1 Tablette, 1 clim | 15 000 F |
| Salle Piste | 7 à 12 pers. | 2 micros, 1 TV, 1 Tablette, 1 clim | 25 000 F |
| Salle Disco | 11 à 30 pers. | 2 micros, 2 TV, 1 Tablette, 2 clim | 40 000 F |

## **2.2 Module de configuration des salles (back-office)**

Le système doit permettre à l'administrateur de configurer chaque salle de manière autonome.

### **Paramètres configurables par salle**

* Nom de la salle  
* Statut (active / inactive)  
* Capacité minimale et maximale  
* Tarif horaire  
* Photos de la salle (ajout/suppression)  
* Description personnalisée

### **Gestion des équipements**

* Liste des équipements avec quantité (micros, TV, tablettes, climatiseurs, etc.)  
* Possibilité d'ajouter de nouveaux types d'équipements  
* Affichage automatique sur la fiche de réservation

### **Gestion des disponibilités**

* Horaires d'ouverture par jour de la semaine  
* Blocage de créneaux spécifiques (maintenance, événements privés)  
* Fermetures exceptionnelles

## **2.3 Fonctionnalités du formulaire de réservation**

### **Informations client**

* Nom (optionnel)  
* Prénoms (obligatoire)  
* Adresse email (obligatoire)  
* Numéro de téléphone (obligatoire, format \+228)

### **Détails de la réservation**

* Choix de salle (Salle De Bain, Salle Piste, Salle Disco)  
* Nombre de personnes  
* Choix de date (calendrier interactif)  
* Choix de circonstance (optionnel) : Anniversaire, Afterwork, Team Building, Date, EVJF, EVJG  
* Demande particulière (champ texte libre, optionnel)

## **2.4 Fonctionnalités administratives (back-office)**

* Tableau de bord des réservations (vue jour/semaine/mois)  
* Gestion des salles (ajout, modification, activation/désactivation)  
* Confirmation/annulation des réservations  
* Historique client et statistiques d'occupation  
* Export des données (Excel/PDF)  
* Notifications automatiques (email/SMS)

# **3\. Parcours Utilisateur**

## **3.1 Côté client**

1. Accès au formulaire (site web ou lien direct)  
2. Saisie des informations personnelles (prénoms, email, téléphone)  
3. Choix de la salle avec visualisation des équipements et tarifs  
4. Indication du nombre de personnes  
5. Sélection de la date via calendrier interactif  
6. Choix de circonstance (optionnel)  
7. Ajout d'une demande particulière (optionnel)  
8. Récapitulatif et validation  
9. Réception d'un email/SMS de confirmation

## **3.2 Côté administrateur**

1. Réception d'une notification de nouvelle réservation  
2. Validation ou demande d'informations complémentaires  
3. Confirmation au client  
4. Mise à jour du planning

# **4\. Spécifications Techniques**

## **4.1 Stack technologique**

### **Backend (Odoo 16 \- LikOS)**

* Framework : Module Odoo 16 personnalisé (LikOS)  
* ORM : Odoo ORM natif  
* API : Controller HTTP REST avec authentification JWT  
* Validation : Contraintes Odoo \+ validation côté controller  
* Documentation API : Swagger/OpenAPI via module dédié  
* Tâches planifiées : Cron Odoo (notifications, rappels)

### **Frontend (Next.js)**

* Framework : Next.js 14+ (App Router)  
* UI Components : Tailwind CSS \+ shadcn/ui  
* State Management : React Query (TanStack Query)  
* Formulaires : React Hook Form \+ Zod  
* Calendrier : react-big-calendar ou FullCalendar  
* Internationalisation : next-intl (français par défaut)

### **Base de données**

* PostgreSQL (base Odoo)  
* Redis (cache sessions JWT)  
* Migrations : Odoo ORM (upgrade automatique des modules)

### **Infrastructure**

* Conteneurisation : Docker \+ Docker Compose (Odoo \+ PostgreSQL \+ Redis)  
* Serveur web : Nginx (reverse proxy \+ SSL)  
* Hébergement : Serveur LikOS ou VPS dédié  
* CI/CD : GitHub Actions \+ déploiement automatisé

## **4.2 Modèle de données (Odoo)**

**Modèles Odoo principaux :**

| Modèle | Champs |
| ----- | ----- |
| flow.salle | name, active, capacite\_min, capacite\_max, tarif\_horaire, description, image\_ids |
| flow.equipement | name, salle\_id (Many2one), type\_id, quantite |
| flow.reservation | salle\_id, client\_id, date, nb\_personnes, circonstance\_id, demande\_particuliere, state |
| flow.circonstance | name (Anniversaire, Afterwork, Team Building, Date, EVJF, EVJG) |
| flow.client | nom, prenoms (required), telephone (required), email (required), partner\_id |
| flow.disponibilite | salle\_id, jour\_semaine, heure\_ouverture, heure\_fermeture |

## **4.3 Contraintes techniques**

* Responsive design (mobile-first, 70% des utilisateurs sur smartphone)  
* Temps de chargement \< 3 secondes  
* Compatible avec les navigateurs courants (Chrome, Firefox, Safari)  
* API REST Odoo avec authentification JWT  
* Compatibilité avec l'écosystème LikOS existant  
* Sauvegarde quotidienne de la base Odoo

## **4.4 Intégrations souhaitées**

* Envoi SMS : NGH (https://extranet.nghcorp.net)  
* WhatsApp Business API (optionnel)  
* Paiement mobile money : TMoney, Flooz (acompte de garantie)  
* Google Calendar pour synchronisation

# **5\. Règles de Gestion**

## **5.1 Politique de réservation**

* Réservation minimum : 2 heures  
* Délai de réservation : minimum 24h à l'avance  
* Annulation gratuite : jusqu'à 48h avant  
* Annulation tardive : acompte non remboursable

## **5.2 Tarification**

* Tarif horaire configuré par salle  
* Possibilité de définir des suppléments (week-end/jours fériés)  
* Forfaits spéciaux configurables (3h, 5h, soirée)  
* Options payantes (décoration, restauration)

## **5.3 Gestion des conflits**

* Vérification en temps réel des disponibilités  
* Blocage automatique des créneaux réservés  
* Gestion des chevauchements horaires  
* Suggestion automatique de salle alternative si indisponibilité

# **6\. Charte Graphique**

## **6.1 Identité visuelle**

* Couleur principale : Bleu nuit (\#1a1a4e)  
* Couleur secondaire : Vert (\#2E7D32)  
* Couleur d'accent : Vert clair (\#4CAF50)  
* Logo Rossignol Karaoke à intégrer  
* Ambiance festive et chaleureuse

## **6.2 Éléments visuels**

* Photos configurables des trois salles  
* Icônes pour chaque type d'équipement  
* Animations légères pour améliorer l'expérience

# **7\. Planning Prévisionnel**

| Phase | Durée | Livrables |
| ----- | ----- | ----- |
| Analyse et conception | 2 jours | Maquettes, spécifications |
| Développement Module Odoo | 4 jours | Modèles, vues, API JWT |
| Développement Frontend Next.js | 4 jours | Interface client, Back-office |
| Intégrations | 2 jours | SMS, Paiement, Calendrier |
| Tests et corrections | 1 jour | Rapport de tests, corrections |
| Déploiement et formation | 1 jour | Mise en production, documentation |
| **Total** | **2 semaines** |  |

# **8\. Critères de Succès**

* Taux d'adoption : 50% des réservations via le formulaire en ligne sous 3 mois  
* Satisfaction client : Note moyenne \> 4/5  
* Réduction des appels téléphoniques de 40%  
* Zéro double réservation  
* Autonomie de l'administrateur pour la configuration des salles

# **9\. Annexes**

## **9.1 Coordonnées de contact**

* **Téléphone :** \+228 70 80 07 07  
* **Email :** lerossignolkaraoke@gmail.com  
* **Instagram :** @LeRossignolKaraoke  
* **Adresse :** Kégué, à 200m de l'Hôtel O'Balkan, Lomé

## **9.2 Configuration initiale des salles**

**Salle De Bain**  
Capacité : 1 à 6 personnes | Tarif : 15 000 F/heure  
Équipements : 2 micros, 1 TV, 1 Tablette, 1 climatiseur

**Salle Piste**  
Capacité : 7 à 12 personnes | Tarif : 25 000 F/heure  
Équipements : 2 micros, 1 TV, 1 Tablette, 1 climatiseur

**Salle Disco**  
Capacité : 11 à 30 personnes | Tarif : 40 000 F/heure  
Équipements : 2 micros, 2 TV, 1 Tablette, 2 climatiseurs

## **9.3 Documents à fournir par le client**

* Photos HD des salles  
* Horaires d'ouverture  
* Conditions générales de vente

*Document rédigé le 25 décembre 2024 \- Version 1.0*

**Spécifications techniques rédigées par :**  
**SEDANA**  
Lomé, Togo  
sedana@sedana.tg