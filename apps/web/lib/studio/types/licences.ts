export type Classification =
  | "not-applicable"
  | "commercial-clear"
  | "conditional"
  | "unknown"
  | "non-commercial"
  | "territory-restricted"

export type LicenceRecord = {
  component: string
  classification: Classification
  code_licence?: string | null
  weights_licence?: string | null
  output_terms?: string | null
  source_url?: string | null
  verified_on?: string | null
  conditions?: string[]
  notes?: string | null
}

export type LicenceSummary = {
  classification: Classification
  blocked: boolean
  conditions: string[]
  components: LicenceRecord[]
}
