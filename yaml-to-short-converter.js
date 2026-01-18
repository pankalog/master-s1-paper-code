import YAML from "yaml";
import SwaggerParser from "@apidevtools/swagger-parser";

const input = process.argv[2];
if (!input) {
  console.error("Usage: node minispec.js <openapi.yaml|json>");
  process.exit(1);
}

const spec = await SwaggerParser.parse(input);

function schemaToType(schema) {
  if (!schema) return "any";
  if (schema.$ref) return schema.$ref.split("/").pop();

  if (schema.enum) return `enum(${schema.enum.map(String).join(",")})`;
  if (schema.type === "array") return `${schemaToType(schema.items)}[]`;
  if (schema.type === "object" || schema.properties) return "object";
  if (schema.format) return schema.format; // uuid, date-time, and other ones i need to return
  if (schema.type) return schema.type;

  // oneOf/anyOf
  if (schema.oneOf) return schema.oneOf.map(schemaToType).join(" | ");
  if (schema.anyOf) return schema.anyOf.map(schemaToType).join(" | ");

  return "any";
}

function extractParams(op) {
  const out = { path: {}, query: {}, header: {} };
  for (const p of op.parameters ?? []) {
    const where = p.in;
    const name = p.name;
    const t = schemaToType(p.schema);
    const key = p.required ? name : `${name}?`;
    if (where === "path") out.path[key] = t;
    else if (where === "query") out.query[key] = t;
    else if (where === "header") out.header[key] = t;
  }
  // remove empties
  return Object.fromEntries(Object.entries(out).filter(([, v]) => Object.keys(v).length));
}

function extractBody(op) {
  const rb = op.requestBody;
  if (!rb) return null;
  const required = !!rb.required;
  const content = rb.content ?? {};
  const json = content["application/json"] ?? Object.values(content)[0];
  const t = schemaToType(json?.schema);
  return required ? t : `${t}?`;
}

function extractResponses(op) {
  const r = {};
  for (const [code, resp] of Object.entries(op.responses ?? {})) {
    const content = resp.content ?? {};
    const json = content["application/json"] ?? Object.values(content)[0];
    const t = schemaToType(json?.schema);
    r[code] = t;
  }
  return r;
}

// Collect operations
const ops = [];
for (const [p, item] of Object.entries(spec.paths ?? {})) {
  for (const method of ["get","post","put","patch","delete","options","head"]) {
    const op = item[method];
    if (!op) continue;
    ops.push({
      id: op.operationId ?? `${method.toUpperCase()} ${p}`,
      m: method.toUpperCase(),
      path: p,
      ...(() => {
        const params = extractParams(op);
        const body = extractBody(op);
        const resp = extractResponses(op);
        const o = {};
        if (Object.keys(params).length) o.params = params;
        if (body) o.body = body;
        if (Object.keys(resp).length) o.returns = resp;
        return o;
      })(),
    });
  }
}

const types = {};
for (const [name, schema] of Object.entries(spec.components?.schemas ?? {})) {
  if (schema.$ref) {
    types[name] = schema.$ref.split("/").pop();
    continue;
  }
  if (schema.enum) {
    types[name] = { enum: schema.enum };
    continue;
  }
  if (schema.type === "object" || schema.properties) {
    const props = {};
    const required = new Set(schema.required ?? []);
    for (const [k, v] of Object.entries(schema.properties ?? {})) {
      props[required.has(k) ? k : `${k}?`] = schemaToType(v);
    }
    types[name] = props;
    continue;
  }
  types[name] = schemaToType(schema);
}

const minispec = {
  meta: { title: spec.info?.title, version: spec.info?.version },
  ops,
  types,
};

process.stdout.write(YAML.stringify(minispec));