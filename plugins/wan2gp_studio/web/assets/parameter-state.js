// WanGP Studio 1.7 - parameter state (ST17-03).
//
// The settings object stays the single source of truth: this module only adds
// bookkeeping on top of it - which value equals the model default, which field
// the user changed, how a reset is scoped, and which keys the current schema
// does not know about (those must survive every edit, reset and model switch).
//
// Rules enforced here:
//   * assigning a value never removes another key;
//   * a value that the model declares inside `custom_settings` is written
//     there, not at the top level;
//   * resetting a field/group/all restores WanGP defaults and keeps every key
//     the schema does not describe (Advanced JSON pass-through);
//   * no numeric clamping: validation happens in parameter-schema, so a
//     rejected keystroke never reaches the settings object.
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.WanGPStudioParameterState = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const schema = (typeof module === "object" && module.exports)
    ? require("./parameter-schema.js")
    : (typeof globalThis !== "undefined" ? globalThis.WanGPStudioParameters : null);

  function clone(value) {
    if (Array.isArray(value)) return value.map(clone);
    if (value && typeof value === "object") {
      const copy = {};
      Object.keys(value).forEach((key) => { copy[key] = clone(value[key]); });
      return copy;
    }
    return value;
  }

  function own(object, key) {
    return Boolean(object) && Object.prototype.hasOwnProperty.call(object, key);
  }

  // input: {settings, defaults, params}
  function create(input) {
    input = input || {};
    const defaults = clone(input.defaults || {});
    const params = Array.isArray(input.params) ? input.params : [];
    let settings = clone(input.settings || {});

    const byKey = {};
    params.forEach((param) => { byKey[param.key] = param; });

    function descriptor(key) {
      return byKey[key] || null;
    }

    // `custom` parameters live inside settings.custom_settings (WanGP's own
    // convention for per-model extras); everything else is top level.
    function target(key) {
      const definition = descriptor(key);
      if (definition && definition.custom) {
        if (!settings.custom_settings || typeof settings.custom_settings !== "object" || Array.isArray(settings.custom_settings)) {
          settings.custom_settings = {};
        }
        return settings.custom_settings;
      }
      return settings;
    }

    function defaultValue(key) {
      const definition = descriptor(key);
      if (definition && definition.custom) {
        const custom = settings.custom_settings;
        return own(defaults.custom_settings, key) ? defaults.custom_settings[key] : undefined;
      }
      if (definition && definition.default !== undefined) return definition.default;
      return own(defaults, key) ? defaults[key] : undefined;
    }

    function value(key) {
      const bucket = target(key);
      if (own(bucket, key)) return bucket[key];
      const definition = descriptor(key);
      if (definition && definition.custom && own(defaults, "custom_settings") && own(defaults.custom_settings, key)) {
        return defaults.custom_settings[key];
      }
      return own(defaults, key) ? defaults[key] : undefined;
    }

    function isModified(key) {
      const definition = descriptor(key);
      if (!definition) return false;
      const current = value(key);
      if (current === undefined) return false;
      const fallback = defaultValue(key);
      if (typeof schema !== "undefined" && schema && schema.valuesEqual) {
        return !schema.valuesEqual(current, fallback, definition.step);
      }
      return current !== fallback;
    }

    function setValue(key, next) {
      const bucket = target(key);
      bucket[key] = next;
      return settings;
    }

    function resetField(key) {
      const definition = descriptor(key);
      const fallback = definition ? defaultValue(key) : (own(defaults, key) ? defaults[key] : undefined);
      if (fallback === undefined) {
        // No default to restore: drop the override so WanGP falls back to its
        // own factory value instead of keeping a stale Studio value.
        const bucket = target(key);
        delete bucket[key];
        return settings;
      }
      setValue(key, clone(fallback));
      return settings;
    }

    function resetGroup(groupId, groupParams) {
      (groupParams || params).forEach((param) => {
        if (param.group === groupId) resetField(param.key);
      });
      return settings;
    }

    // Everything the schema knows goes back to defaults; every key that WanGP
    // (or a plugin, or hand-edited JSON) added stays exactly as it was.
    function resetAll() {
      const unknown = unknownKeys();
      const media = Object.keys(settings).filter((key) => {
        return !byKey[key] && (schema && schema.isMediaKey ? schema.isMediaKey(key) : true);
      });
      const preserved = {};
      unknown.concat(media).forEach((key) => {
        if (own(settings, key)) preserved[key] = clone(settings[key]);
      });
      const customExtra = settings.custom_settings && typeof settings.custom_settings === "object" && !Array.isArray(settings.custom_settings)
        ? clone(settings.custom_settings)
        : null;
      settings = clone(defaults);
      Object.keys(preserved).forEach((key) => { settings[key] = preserved[key]; });
      if (customExtra) {
        // custom_settings holds both schema-known custom params (reset above)
        // and unknown ones; only the unknown ones come back.
        const restored = {};
        Object.keys(customExtra).forEach((key) => {
          if (!byKey[key]) restored[key] = customExtra[key];
        });
        settings.custom_settings = Object.assign({}, defaults.custom_settings ? clone(defaults.custom_settings) : {}, restored);
      }
      return settings;
    }

    function knownKeys() {
      return Object.keys(byKey);
    }

    // Keys that neither the schema nor the factory defaults describe.
    function unknownKeys() {
      return Object.keys(settings).filter((key) => {
        if (byKey[key]) return false;
        if (own(defaults, key)) return false;
        if (schema && schema.NON_PARAMETER_KEYS && schema.NON_PARAMETER_KEYS[key]) return false;
        if (key === "custom_settings" || key === "model_type" || key === "settings_version") return false;
        return true;
      });
    }

    function modifiedKeys() {
      return params.filter((param) => isModified(param.key)).map((param) => param.key);
    }

    function replaceSettings(next) {
      settings = clone(next || {});
      return settings;
    }

    function replaceDefaults(next, nextParams) {
      const incoming = clone(next || {});
      Object.keys(incoming).forEach((key) => {
        defaults[key] = incoming[key];
        const definition = byKey[key];
        if (definition) definition.default = incoming[key];
      });
      if (Array.isArray(nextParams)) {
        nextParams.forEach((param) => { byKey[param.key] = param; });
      }
      return defaults;
    }

    // Explicit five-state vocabulary (ST17-03): default | modified | inherited |
    // unsupported. A key can be both inherited and modified (the local value still
    // exists as a fallback), so the caller decides the precedence it wants.
    function stateOf(key, options) {
      options = options || {};
      const inherited = Array.isArray(options.inherited) && options.inherited.indexOf(key) >= 0;
      const unsupported = Array.isArray(options.unsupported) && options.unsupported.indexOf(key) >= 0;
      if (unsupported) return "unsupported";
      if (inherited) return "inherited";
      return isModified(key) ? "modified" : "default";
    }

    function toJSON() {
      return clone(settings);
    }

    function snapshot() {
      return { settings: clone(settings), defaults: clone(defaults) };
    }

    return {
      get settings() { return settings; },
      get defaults() { return defaults; },
      params: params,
      byKey: byKey,
      descriptor: descriptor,
      value: value,
      defaultValue: defaultValue,
      isModified: isModified,
      stateOf: stateOf,
      setValue: setValue,
      resetField: resetField,
      resetGroup: resetGroup,
      resetAll: resetAll,
      knownKeys: knownKeys,
      unknownKeys: unknownKeys,
      modifiedKeys: modifiedKeys,
      replaceSettings: replaceSettings,
      replaceDefaults: replaceDefaults,
      toJSON: toJSON,
      snapshot: snapshot
    };
  }

  return { create: create, clone: clone };
});
