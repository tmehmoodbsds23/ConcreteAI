import {
  BarChart3,
  GitCompare,
  History,
  Info,
  LayoutDashboard,
  ScanSearch,
  type LucideIcon,
} from 'lucide-react'
import type { PageId } from '../../context/NavigationContext'

export interface NavigationItem {
  id: PageId
  label: string
  shortLabel: string
  description: string
  icon: LucideIcon
}

export const NAVIGATION_ITEMS: NavigationItem[] = [
  {
    id: 'dashboard',
    label: 'Dashboard',
    shortLabel: 'Overview',
    description: 'System overview and model readiness',
    icon: LayoutDashboard,
  },
  {
    id: 'detection',
    label: 'Crack Detection',
    shortLabel: 'Analyze',
    description: 'Upload, classify and explain an image',
    icon: ScanSearch,
  },
  {
    id: 'history',
    label: 'Analysis History',
    shortLabel: 'History',
    description: 'Saved local analyses and PDF reports',
    icon: History,
  },
  {
    id: 'comparison',
    label: 'Model Comparison',
    shortLabel: 'Compare',
    description: 'Independent predictions side by side',
    icon: GitCompare,
  },
  {
    id: 'performance',
    label: 'Model Performance',
    shortLabel: 'Metrics',
    description: 'Evaluated metrics from the backend',
    icon: BarChart3,
  },
  {
    id: 'about',
    label: 'About ConcreteAI',
    shortLabel: 'About',
    description: 'Architecture and product principles',
    icon: Info,
  },
]
