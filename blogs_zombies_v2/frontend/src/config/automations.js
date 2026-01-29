/**
 * Automation Registry
 *
 * This is the central configuration for all growth marketing automations.
 * To add a new automation:
 * 1. Add its config to the `automations` array below
 * 2. Create the corresponding page component in /pages/automations/
 * 3. Add the route in App.jsx
 */

import { Newspaper, Mail, Share2, TrendingUp, Bot, MessageSquare, Search, Users, Github, Target, Cpu, Send, BarChart2, DollarSign } from 'lucide-react'

export const automations = [
  {
    id: 'blogs-zombies',
    name: 'Blogs Zombies',
    shortName: 'Blogs',
    description: 'AI-powered blog content generation across 10 niche sites',
    longDescription: 'Automatically generate SEO-optimized articles for your network of blogs. Scrapes trending topics, classifies by relevance, generates content with Claude AI, validates SEO, and publishes.',
    icon: Newspaper,
    color: 'blue',
    gradient: 'from-blue-500 to-blue-600',
    route: '/dashboard/automations/blogs-zombies',
    settingsRoute: '/dashboard/automations/blogs-zombies/settings',
    enabled: true,
    category: 'content',
    features: [
      '10 niche blog sites',
      'AI content generation (Claude)',
      '7 data sources (HN, GitHub, Reddit, etc.)',
      'SEO validation (min score 60)',
      'Scheduled publishing',
    ],
    metrics: [
      { key: 'articles', label: 'Articles', icon: Newspaper },
      { key: 'blogs', label: 'Active Blogs', icon: Bot },
      { key: 'seoScore', label: 'Avg SEO Score', icon: TrendingUp },
    ]
  },
  {
    id: 'github-scout',
    name: 'GitHub Scout',
    shortName: 'Scout',
    description: 'Discover trending GitHub repos for API opportunities',
    longDescription: 'Automatically tracks trending GitHub repositories, analyzes their API feasibility potential, and scores them for monetization opportunities. Helps identify the next tool to wrap into an API.',
    icon: Github,
    color: 'gray',
    gradient: 'from-neutral-700 to-neutral-900',
    route: '/dashboard/automations/github-scout',
    enabled: true,
    category: 'content',
    features: [
      'GitHub trending scraping',
      'API feasibility scoring',
      'Domain tag detection',
      'Historical tracking',
      'Multi-language support',
    ],
    metrics: [
      { key: 'repos', label: 'Repos Tracked', icon: Github },
      { key: 'avgScore', label: 'Avg Score', icon: TrendingUp },
      { key: 'highScore', label: 'High Score', icon: Bot },
    ]
  },
  {
    id: 'functory-scouting',
    name: 'Functory Scouting',
    shortName: 'Scouting',
    description: 'Identify developers with compute-intensive code for Functory',
    longDescription: 'Automatically identifies and qualifies developers with compute-intensive projects (ML, GPU, HPC). Scores prospects based on deployment friction, visibility, adoption needs, and monetization potential. Perfect for finding Functory customers.',
    icon: Target,
    color: 'purple',
    gradient: 'from-violet-500 to-purple-600',
    route: '/dashboard/automations/functory-scouting',
    enabled: true,
    category: 'outreach',
    features: [
      'ML/AI developer detection',
      'HPC/simulation code analysis',
      'Functory Fit Score (0-12)',
      '4 target profiles',
      'Outreach tracking',
      'Prospect CRM',
    ],
    metrics: [
      { key: 'prospects', label: 'Prospects', icon: Users },
      { key: 'priority', label: 'Priority', icon: Target },
      { key: 'contacted', label: 'Contacted', icon: Send },
    ]
  },
  {
    id: 'data-analyst-scout',
    name: 'Data Analyst Scout',
    shortName: 'Analysts',
    description: 'Find undervalued data analyst repos that are not monetized',
    longDescription: 'Discover undervalued GitHub repositories from data analysts that lack monetization (no sponsors, no donations). Find high-quality data analysis projects with untapped potential - notebooks, visualizations, dashboards, and ETL pipelines that deserve more attention.',
    icon: BarChart2,
    color: 'green',
    gradient: 'from-emerald-500 to-teal-600',
    route: '/dashboard/automations/data-analyst-scout',
    enabled: true,
    category: 'content',
    features: [
      'Undervalued repo detection',
      'Monetization signal analysis',
      'Quality scoring (notebooks, docs)',
      'Data tools detection (pandas, etc.)',
      '6 analysis categories',
      'GitHub search automation',
    ],
    metrics: [
      { key: 'repos', label: 'Repos Found', icon: BarChart2 },
      { key: 'notMonetized', label: 'Not Monetized', icon: DollarSign },
      { key: 'undervalued', label: 'Undervalued', icon: TrendingUp },
    ]
  },
  {
    id: 'email-sequences',
    name: 'Email Sequences',
    shortName: 'Email',
    description: 'Automated cold outreach and nurture campaigns',
    longDescription: 'Build and automate email sequences for cold outreach, lead nurturing, and customer onboarding. Track opens, clicks, and replies.',
    icon: Mail,
    color: 'purple',
    gradient: 'from-purple-500 to-purple-600',
    route: '/dashboard/automations/email-sequences',
    enabled: false,
    comingSoon: true,
    category: 'outreach',
    features: [
      'Multi-step sequences',
      'Personalization tokens',
      'A/B testing',
      'Analytics & tracking',
    ],
    metrics: [
      { key: 'sent', label: 'Emails Sent', icon: Mail },
      { key: 'openRate', label: 'Open Rate', icon: TrendingUp },
      { key: 'replyRate', label: 'Reply Rate', icon: MessageSquare },
    ]
  },
  {
    id: 'social-autopilot',
    name: 'Social Autopilot',
    shortName: 'Social',
    description: 'Cross-platform content repurposing and scheduling',
    longDescription: 'Automatically repurpose your blog content into social media posts. Schedule across Twitter/X, LinkedIn, and other platforms.',
    icon: Share2,
    color: 'pink',
    gradient: 'from-pink-500 to-pink-600',
    route: '/dashboard/automations/social-autopilot',
    enabled: false,
    comingSoon: true,
    category: 'content',
    features: [
      'Content repurposing',
      'Multi-platform scheduling',
      'Engagement analytics',
      'Best time optimization',
    ],
    metrics: [
      { key: 'posts', label: 'Posts Scheduled', icon: Share2 },
      { key: 'engagement', label: 'Engagement', icon: TrendingUp },
    ]
  },
  {
    id: 'lead-scoring',
    name: 'Lead Scoring',
    shortName: 'Leads',
    description: 'AI-powered lead qualification and routing',
    longDescription: 'Automatically score and qualify leads based on behavior, firmographics, and engagement. Route hot leads to sales instantly.',
    icon: TrendingUp,
    color: 'green',
    gradient: 'from-emerald-500 to-emerald-600',
    route: '/dashboard/automations/lead-scoring',
    enabled: false,
    comingSoon: true,
    category: 'sales',
    features: [
      'Behavioral scoring',
      'Firmographic enrichment',
      'Auto-routing rules',
      'Slack/CRM integration',
    ],
    metrics: [
      { key: 'leads', label: 'Total Leads', icon: Users },
      { key: 'qualified', label: 'Qualified', icon: TrendingUp },
    ]
  },
  {
    id: 'seo-monitor',
    name: 'SEO Monitor',
    shortName: 'SEO',
    description: 'Track rankings and optimize for search visibility',
    longDescription: 'Monitor your keyword rankings, track competitors, and get actionable SEO recommendations powered by AI.',
    icon: Search,
    color: 'amber',
    gradient: 'from-amber-500 to-orange-500',
    route: '/dashboard/automations/seo-monitor',
    enabled: false,
    comingSoon: true,
    category: 'content',
    features: [
      'Keyword tracking',
      'Competitor analysis',
      'AI recommendations',
      'Rank alerts',
    ],
    metrics: [
      { key: 'keywords', label: 'Keywords', icon: Search },
      { key: 'avgPosition', label: 'Avg Position', icon: TrendingUp },
    ]
  },
]

// Get automation by ID
export const getAutomation = (id) => automations.find(a => a.id === id)

// Get enabled automations
export const getEnabledAutomations = () => automations.filter(a => a.enabled)

// Get automations by category
export const getAutomationsByCategory = (category) => automations.filter(a => a.category === category)

// Categories
export const categories = [
  { id: 'content', name: 'Content', description: 'Content creation and distribution' },
  { id: 'outreach', name: 'Outreach', description: 'Email and messaging automation' },
  { id: 'sales', name: 'Sales', description: 'Lead management and conversion' },
]
