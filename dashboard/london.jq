# Extend the stock dashboard's synthetic staff picker and keep the property visible.
map(
  if .id == "desk" then .name = $label
  elif .id == "staff-page" then .name = "Staff & Kitchen"
  else . end
)
| walk(
    if type == "string" then
      gsub("\"staff-floor03\",\"staff-evening\""; "\"staff-floor03\",\"staff-evening\",\"staff-kitchen\"")
      | sub("staff-floor03\\|staff-evening\\)"; "staff-floor03|staff-evening|staff-kitchen)")
    else . end
  )
| . + [first(.[] | select(.id == "pick-staff-evening")) |
    .id = "pick-staff-kitchen" | .name = ($label + " · Kitchen") |
    .label = "Kitchen" | .payload = "staff-kitchen" | .order = 4]
