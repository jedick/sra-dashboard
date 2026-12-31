# SRA Dashboard theme

## Workspace theme (AI/BI dashboards)

Settings > Appearance > AI/BI > Theme. Preview in light mode.

| Setting                      | Value     |
|------------------------------|-----------|
| Canvas background            | `#F1F4EE` |
| Widget background            | `#FFFFFF` |
| Widget border                | `#D5DDD0` |
| Selection                    | `#D99A2B` |
| Corner radius                | 8         |
| Shadow                       | none      |
| Title alignment              | left      |
| Title and default text color | `#1D2B24` |
| Axis color                   | `#8A968C` |
| Grid color                   | `#E3E8DF` |
| Font family and size         | Auto      |

Categorical colors, in order:

| #  | Color     |
|----|-----------|
| 1  | `#3F7F93` |
| 2  | `#D99A2B` |
| 3  | `#5A9E4B` |
| 4  | `#B5563C` |
| 5  | `#1F5C45` |
| 6  | `#E3B98F` |
| 7  | `#7A5C8E` |
| 8  | `#A8B545` |
| 9  | `#6B6F6A` |
| 10 | `#C97B9A` |

After saving, apply the workspace theme in each dashboard's settings and publish again.
Dashboards keep a snapshot of the theme, so repeat this after every theme change.
See https://docs.databricks.com/aws/en/ai-bi/admin/themes

## Workspace theme colors used on the web pages (theme.css)

| Color     | Workspace theme use       | Web page use                                               |
|-----------|---------------------------|------------------------------------------------------------|
| `#3F7F93` | Categorical 1             | Header background, links, card headings, card hover border |
| `#D99A2B` | Selection, categorical 2  | Current page underline, focus ring, left border band       |
| `#F1F4EE` | Canvas background         | Page background                                            |
| `#FFFFFF` | Widget background         | Card background, header text and link accents              |
| `#D5DDD0` | Widget border             | Card borders                                               |
| `#1D2B24` | Title and default text    | Body text                                                  |

Header border colors that are not in the workspace theme (from the NCBI SRA page):
`#005D97` (blue, middle band) and `#D1D1D1` (gray, right band).
