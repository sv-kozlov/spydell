# Button component token example

This sample `Button` illustrates the structure of paths and aliases. Use the project's own catalog for actual names.

| Axis | Values | What changes |
| --- | --- | --- |
| `size` | `s`, `m` | Button height |
| `variant` | `primary`, `secondary` | Styling for primary and secondary actions |
| `state` | `default`, `disabled` | Background override for a disabled button |

Here is a complete JSON example for a project that uses `value`, `type`, and `description` fields.

```json
{
  "button": {
    "size": {
      "s": {
        "height": { "value": "{control.height.compact}", "type": "sizing", "description": "Compact button height" }
      },
      "m": {
        "height": { "value": "{control.height.regular}", "type": "sizing", "description": "Regular button height" }
      }
    },
    "variant": {
      "primary": {
        "background": { "value": "{action.primary.background}", "type": "color", "description": "Primary action background" }
      },
      "secondary": {
        "background": { "value": "{action.secondary.background}", "type": "color", "description": "Secondary action background" }
      }
    },
    "state": {
      "disabled": {
        "background": { "value": "{action.disabled.background}", "type": "color", "description": "Disabled action background" }
      }
    }
  }
}
```

The build tool selects height by `size`. In the `default` state, `variant` sets the background. In the `disabled` state,
a shared token overrides the background for both variants. Thus `m / primary / disabled` gets its height from `size.m`
and its background from `state.disabled`. The slot contract controls icon visibility. Text-dependent width remains a layout rule.

If disabled buttons have different backgrounds, move the override into each variant, for example
`button.variant.primary.state.disabled.background` and `button.variant.secondary.state.disabled.background`.
