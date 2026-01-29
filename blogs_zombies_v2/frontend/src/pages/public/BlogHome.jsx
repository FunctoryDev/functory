import { useParams } from 'react-router-dom'

// Import custom blog designs
import AutoPyLab from './blogs/AutoPyLab'
import FlowAgentLab from './blogs/FlowAgentLab'
import PipeDashLab from './blogs/PipeDashLab'
import WeekendSaaSLab from './blogs/WeekendSaaSLab'
import SimpleLessOps from './blogs/SimpleLessOps'
import MediaToolSmith from './blogs/MediaToolSmith'
import QuantBackLab from './blogs/QuantBackLab'
import GrowthAutoLab from './blogs/GrowthAutoLab'
import RealWorldPyHub from './blogs/RealWorldPyHub'
import AgentToolFoundry from './blogs/AgentToolFoundry'

// Fallback generic blog (original design)
import GenericBlog from './GenericBlog'

// Map domains to custom components
const customBlogs = {
  'autopylab.com': AutoPyLab,
  'flowagentlab.com': FlowAgentLab,
  'pipedashlab.com': PipeDashLab,
  'weekendsaaslab.com': WeekendSaaSLab,
  'simplelessops.com': SimpleLessOps,
  'mediatoolsmith.com': MediaToolSmith,
  'quantbacklab.com': QuantBackLab,
  'growthautolab.com': GrowthAutoLab,
  'realworldpyhub.com': RealWorldPyHub,
  'agenttoolfoundry.com': AgentToolFoundry,
}

export default function BlogHome() {
  const { domain } = useParams()

  // Check if we have a custom design for this domain
  const CustomBlogComponent = customBlogs[domain]

  if (CustomBlogComponent) {
    return <CustomBlogComponent />
  }

  // Fallback to generic design
  return <GenericBlog domain={domain} />
}
