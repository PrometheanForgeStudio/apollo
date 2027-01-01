"use client"

import { Reviews } from "@workspace/studio-web/reviews/reviews"

import { downloadListing } from "@/components/studio/gates"

export default function ReviewsPage() {
  return <Reviews evidence={downloadListing} />
}
