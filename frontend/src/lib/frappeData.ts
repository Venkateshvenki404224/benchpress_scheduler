// frappe-ui's data layer, and only that (plan 40 D-05, T-47). The app uses setConfig (main.ts, the one resourceFetcher),
// createResource, and createListResource / createDocumentResource for Frappe's own doctypes (screens). Its root barrel (`frappe-ui`, src/index.ts) also re-exports
// every frappe-ui component, and their stylesheets (the old toast library's styles among them) reach the host bundle even
// though the components are tree-shaken. vite.config.ts therefore points the bare `frappe-ui` import at this file, so
// `import { createResource } from 'frappe-ui'` keeps working and brings no CSS. Type-checking still reads the real
// package. To use another frappe-ui export, re-export it here from its own module.
//
// The paths go through node_modules on purpose: frappe-ui's package `exports` map lists no sub-path for these modules.
export { setConfig, getConfig } from '../../node_modules/frappe-ui/src/utils/config'
export { createResource } from '../../node_modules/frappe-ui/src/resources/resources.js'
export { createListResource } from '../../node_modules/frappe-ui/src/resources/listResource.js'
export { createDocumentResource } from '../../node_modules/frappe-ui/src/resources/documentResource.js'
