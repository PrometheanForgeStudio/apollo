/**
 * What a plugin's script may import from the app, so that both use the same copy. The names are
 * `plugin-sdk/shared.json`, which the build kit reads; a test holds the two alike. An app shares
 * more of its own with `share`.
 */
import * as ApiClient from "@workspace/api-client"
import * as AppShellApi from "@workspace/app-shell/api"
import * as AppShellApp from "@workspace/app-shell/app"
import * as AppShellAuthProvider from "@workspace/app-shell/auth-provider"
import * as AppShellCapabilitiesProvider from "@workspace/app-shell/capabilities-provider"
import * as AppShellFeatures from "@workspace/app-shell/features"
import * as AppShellLibAppearance from "@workspace/app-shell/lib/appearance"
import * as AppShellLibFormat from "@workspace/app-shell/lib/format"
import * as AppShellLibTime from "@workspace/app-shell/lib/time"
import * as AppShellNav from "@workspace/app-shell/nav"
import * as AppShellShell from "@workspace/app-shell/shell"
import * as I18n from "@workspace/i18n"
import * as UiAlert from "@workspace/ui/components/alert"
import * as UiAlertDialog from "@workspace/ui/components/alert-dialog"
import * as UiAvatar from "@workspace/ui/components/avatar"
import * as UiBadge from "@workspace/ui/components/badge"
import * as UiBreadcrumb from "@workspace/ui/components/breadcrumb"
import * as UiButton from "@workspace/ui/components/button"
import * as UiCard from "@workspace/ui/components/card"
import * as UiCheckbox from "@workspace/ui/components/checkbox"
import * as UiCollapsible from "@workspace/ui/components/collapsible"
import * as UiCombobox from "@workspace/ui/components/combobox"
import * as UiDialog from "@workspace/ui/components/dialog"
import * as UiDropdownMenu from "@workspace/ui/components/dropdown-menu"
import * as UiEmpty from "@workspace/ui/components/empty"
import * as UiField from "@workspace/ui/components/field"
import * as UiHoverCard from "@workspace/ui/components/hover-card"
import * as UiInput from "@workspace/ui/components/input"
import * as UiInputGroup from "@workspace/ui/components/input-group"
import * as UiItem from "@workspace/ui/components/item"
import * as UiLabel from "@workspace/ui/components/label"
import * as UiNativeSelect from "@workspace/ui/components/native-select"
import * as UiPopover from "@workspace/ui/components/popover"
import * as UiProgress from "@workspace/ui/components/progress"
import * as UiRadioGroup from "@workspace/ui/components/radio-group"
import * as UiScrollArea from "@workspace/ui/components/scroll-area"
import * as UiSelect from "@workspace/ui/components/select"
import * as UiSeparator from "@workspace/ui/components/separator"
import * as UiSheet from "@workspace/ui/components/sheet"
import * as UiSidebar from "@workspace/ui/components/sidebar"
import * as UiSkeleton from "@workspace/ui/components/skeleton"
import * as UiSlider from "@workspace/ui/components/slider"
import * as UiSpinner from "@workspace/ui/components/spinner"
import * as UiSwitch from "@workspace/ui/components/switch"
import * as UiTable from "@workspace/ui/components/table"
import * as UiTabs from "@workspace/ui/components/tabs"
import * as UiTextarea from "@workspace/ui/components/textarea"
import * as UiToggle from "@workspace/ui/components/toggle"
import * as UiToggleGroup from "@workspace/ui/components/toggle-group"
import * as UiTooltip from "@workspace/ui/components/tooltip"
import * as UiLibUtils from "@workspace/ui/lib/utils"
import * as NextLink from "next/link"
import * as NextNavigation from "next/navigation"
import * as ReactI18next from "react-i18next"

import { share } from "@workspace/plugin-sdk/shared"

const SHARED = {
  "@workspace/api-client": ApiClient,
  "@workspace/app-shell/api": AppShellApi,
  "@workspace/app-shell/app": AppShellApp,
  "@workspace/app-shell/auth-provider": AppShellAuthProvider,
  "@workspace/app-shell/capabilities-provider": AppShellCapabilitiesProvider,
  "@workspace/app-shell/features": AppShellFeatures,
  "@workspace/app-shell/lib/appearance": AppShellLibAppearance,
  "@workspace/app-shell/lib/format": AppShellLibFormat,
  "@workspace/app-shell/lib/time": AppShellLibTime,
  "@workspace/app-shell/nav": AppShellNav,
  "@workspace/app-shell/shell": AppShellShell,
  "@workspace/i18n": I18n,
  "@workspace/ui/components/alert": UiAlert,
  "@workspace/ui/components/alert-dialog": UiAlertDialog,
  "@workspace/ui/components/avatar": UiAvatar,
  "@workspace/ui/components/badge": UiBadge,
  "@workspace/ui/components/breadcrumb": UiBreadcrumb,
  "@workspace/ui/components/button": UiButton,
  "@workspace/ui/components/card": UiCard,
  "@workspace/ui/components/checkbox": UiCheckbox,
  "@workspace/ui/components/collapsible": UiCollapsible,
  "@workspace/ui/components/combobox": UiCombobox,
  "@workspace/ui/components/dialog": UiDialog,
  "@workspace/ui/components/dropdown-menu": UiDropdownMenu,
  "@workspace/ui/components/empty": UiEmpty,
  "@workspace/ui/components/field": UiField,
  "@workspace/ui/components/hover-card": UiHoverCard,
  "@workspace/ui/components/input": UiInput,
  "@workspace/ui/components/input-group": UiInputGroup,
  "@workspace/ui/components/item": UiItem,
  "@workspace/ui/components/label": UiLabel,
  "@workspace/ui/components/native-select": UiNativeSelect,
  "@workspace/ui/components/popover": UiPopover,
  "@workspace/ui/components/progress": UiProgress,
  "@workspace/ui/components/radio-group": UiRadioGroup,
  "@workspace/ui/components/scroll-area": UiScrollArea,
  "@workspace/ui/components/select": UiSelect,
  "@workspace/ui/components/separator": UiSeparator,
  "@workspace/ui/components/sheet": UiSheet,
  "@workspace/ui/components/sidebar": UiSidebar,
  "@workspace/ui/components/skeleton": UiSkeleton,
  "@workspace/ui/components/slider": UiSlider,
  "@workspace/ui/components/spinner": UiSpinner,
  "@workspace/ui/components/switch": UiSwitch,
  "@workspace/ui/components/table": UiTable,
  "@workspace/ui/components/tabs": UiTabs,
  "@workspace/ui/components/textarea": UiTextarea,
  "@workspace/ui/components/toggle": UiToggle,
  "@workspace/ui/components/toggle-group": UiToggleGroup,
  "@workspace/ui/components/tooltip": UiTooltip,
  "@workspace/ui/lib/utils": UiLibUtils,
  "next/link": NextLink,
  "next/navigation": NextNavigation,
  "react-i18next": ReactI18next,
}

for (const [name, module] of Object.entries(SHARED)) share(name, module)
