import { defineManifest } from '@crxjs/vite-plugin'

export default defineManifest({
  manifest_version: 3,
  name: 'AlgoScope',
  version: '1.0.0',
  description: 'AI-powered DSA visualization and learning companion',

  action: {
    default_popup: 'index.html',
    default_title: 'AlgoScope',
  },

  permissions: ['activeTab', 'storage'],
  host_permissions: ['http://127.0.0.1:8000/*'],
})