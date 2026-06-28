import {
  BookOpen,
  Boxes,
  Code2,
  Database,
  Container,
  Globe,
  Home,
  Layers,
  Lock,
  Map,
  Plug,
  Server,
  Settings,
  Shield,
  Workflow,
} from 'lucide-react';
import type { DocsAppsConfig } from 'docs-apps';

export const config: DocsAppsConfig = {
  project: {
    organization: 'SEDANA',
    title: 'Rossignol Booking - Documentation technique',
    summary:
      'Système de réservation en ligne pour les salles de karaoké privatives de Rossignol Karaoke (Lomé, Togo). Stack : Odoo 16 (LikOS) + Next.js 14 + PostgreSQL + Docker.',
    eyebrow: 'Cahier de spécifications & guide développeur',
    logoInitials: 'RK',
    meta: [
      { label: 'Version', value: '1.0.0' },
      { label: 'Date', value: 'Juin 2026' },
      { label: 'Client', value: 'Rossignol Karaoke' },
      { label: 'Éditeur', value: 'SEDANA' },
    ],
    stats: [
      { value: '3', label: 'Salles' },
      { value: '8', label: 'Modèles Odoo' },
      { value: '35+', label: 'Endpoints API' },
      { value: '4', label: 'Services Docker' },
    ],
  },
  theme: {
    brand: '#1a1a4e',
    brandDark: '#0f0f30',
    accent: '#4CAF50',
    ink: '#1a1a4e',
    muted: '#64748b',
    line: '#e2e8f0',
    paper: '#ffffff',
    wash: '#f8fafc',
  },
  homeContentId: '01-contexte-objectifs',
  navigation: [
    { id: 'home', label: "Vue d'ensemble", path: '/', icon: Home, kind: 'home' },
    {
      id: 'specs',
      label: 'Spécifications',
      kind: 'group',
      children: [
        { id: 'ctx', label: 'Contexte & objectifs', contentId: '01-contexte-objectifs', icon: BookOpen },
        { id: 'perim', label: 'Périmètre fonctionnel', contentId: '02-perimetre-fonctionnel', icon: Layers },
        { id: 'rules', label: 'Règles de gestion', contentId: '03-regles-gestion', icon: Workflow },
        { id: 'journeys', label: 'Parcours utilisateur', contentId: '04-parcours-utilisateur', icon: Map },
      ],
    },
    {
      id: 'tech',
      label: 'Architecture technique',
      kind: 'group',
      children: [
        { id: 'arch', label: 'Architecture globale', contentId: '05-architecture', icon: Boxes },
        { id: 'stack', label: 'Stack technologique', contentId: '06-stack-technique', icon: Server },
        { id: 'data', label: 'Modèle de données', contentId: '07-modele-donnees', icon: Database },
        { id: 'api', label: 'API REST', contentId: '08-api-rest', icon: Code2 },
        { id: 'security', label: 'Sécurité & JWT', contentId: '09-securite', icon: Shield },
      ],
    },
    {
      id: 'apps',
      label: 'Applications',
      kind: 'group',
      children: [
        { id: 'frontend', label: 'Frontend Next.js', contentId: '10-frontend', icon: Globe },
        { id: 'backend', label: 'Module Odoo', contentId: '11-backend-odoo', icon: Settings },
        { id: 'docker', label: 'Docker & déploiement', contentId: '12-docker-deploiement', icon: Container },
      ],
    },
    {
      id: 'ops',
      label: 'Exploitation',
      kind: 'group',
      children: [
        { id: 'dev', label: 'Guide développeur', contentId: '13-guide-developpeur', icon: Code2 },
        { id: 'integrations', label: 'Intégrations', contentId: '14-integrations', icon: Plug },
        { id: 'roadmap', label: 'Roadmap & backlog', contentId: '15-roadmap', icon: Lock },
      ],
    },
  ],
  plugins: {
    auth: {
      storageKey: 'rossignol-booking-docs-auth-liksoft',
      loginTitle: 'Accès documentation',
      loginSubtitle: 'Réservé à l\'équipe Liksoft et Rossignol Karaoke',
      defaultLoginEmail: 'admin@liksoft.tg',
      defaultLoginPassword: 'connexion',
      defaultUsers: [
        {
          id: 'u-admin',
          name: 'Admin Liksoft',
          email: 'admin@liksoft.tg',
          role: 'admin',
          password: 'connexion',
        },
      ],
    },
    editor: {
      storageKey: 'rossignol-booking-docs-editor',
    },
    development: {
      storageKey: 'rossignol-booking-docs-dev',
      modules: [
        { id: 'm-frontend', title: 'Frontend Next.js (parcours client)', trackInV1: true },
        { id: 'm-api', title: 'API REST Odoo + JWT', trackInV1: true },
        { id: 'm-odoo', title: 'Module Odoo (modèles & back-office)', trackInV1: true },
        { id: 'm-docker', title: 'Docker Compose & infrastructure', trackInV1: true },
        { id: 'm-notif', title: 'SEED Messages (SMS + Email)', trackInV1: true },
        { id: 'm-payment', title: 'Paiement mobile money', trackInV1: false },
        { id: 'm-admin-spa', title: 'Dashboard admin Next.js', trackInV1: false },
        { id: 'm-prod', title: 'Mise en production (SSL, Nginx)', trackInV1: true },
      ],
    },
  },
};