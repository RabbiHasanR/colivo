import type { Handler, NextFn, RequestContext } from './types';

type Fields = Record<string, unknown>;

/**
 * One API object as a cache resource. Its id is its `id`, or the field
 * `named` (a month's meal grid is named by its month); an object with
 * neither is the only one of its type.
 */
function toResource(type: string, fields: Fields, named?: unknown) {
  const { id, ...attributes } = fields;
  const key = typeof named === 'string' ? fields[named] : id;
  return { type, id: typeof key === 'string' ? key : type, attributes };
}

/**
 * WarpDrive's cache understands JSON:API; the API sends plain data (group
 * 10). A request naming its record type in `options.resource` has its
 * answer reshaped into resources, so the cache keeps them as records:
 * a list, one object, or (with `options.list`) a list inside an object
 * whose other fields become the document's meta. Requests naming no type
 * (log-in, uploads, file links) pass through untouched.
 */
export function createRecordsHandler(): Handler {
  return {
    async request<T>(context: RequestContext, next: NextFn<T>) {
      const { content } = await next(context.request);
      const type = context.request.options?.['resource'];
      if (typeof type !== 'string') return content;
      if (content === null) return { data: null } as T;
      if (Array.isArray(content)) {
        return {
          data: content.map((each: Fields) => toResource(type, each)),
        } as T;
      }
      const list = context.request.options?.['list'];
      if (typeof list === 'string') {
        const { [list]: items, ...meta } = content as Fields;
        return {
          data: (items as Fields[]).map((each) => toResource(type, each)),
          meta,
        } as T;
      }
      const named = context.request.options?.['id'];
      return { data: toResource(type, content as Fields, named) } as T;
    },
  };
}
