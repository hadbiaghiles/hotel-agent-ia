// BFF Django générique : relaie /api/django/<path> vers Django /api/<path>.
// Le JWT vient du header Authorization envoyé par le client ; aucun token
// ni secret n'est stocké côté serveur. Erreurs Django relayées avec leur statut.
import type { NextRequest } from "next/server";
import { relayToDjango } from "../djangoApi";

type Ctx = { params: Promise<{ path: string[] }> };

async function handler(req: NextRequest, ctx: Ctx): Promise<Response> {
  const { path } = await ctx.params;
  return relayToDjango(req, path.join("/"));
}

export async function GET(req: NextRequest, ctx: Ctx) {
  return handler(req, ctx);
}
export async function POST(req: NextRequest, ctx: Ctx) {
  return handler(req, ctx);
}
export async function PUT(req: NextRequest, ctx: Ctx) {
  return handler(req, ctx);
}
export async function PATCH(req: NextRequest, ctx: Ctx) {
  return handler(req, ctx);
}
export async function DELETE(req: NextRequest, ctx: Ctx) {
  return handler(req, ctx);
}
