# React Query hooks pattern

Applies to files under `**/reactQuery/**/*.{ts,tsx}`. Rule `FE-4` points here.

Follow the established pattern in `src/reactQuery/hooks/useOwners.tsx`:

```tsx
export const useGetOwnerById = (id: number, enabled: boolean) => {
    return useQuery({
        queryKey: ownerKeys.single(id),
        queryFn: async () => (await nautilusGetRequest(`/api/universe/owners/${id}`)).data,
        enabled,
    });
};
```

- Use `nautilusGetRequest` / `nautilusPostRequest` etc. from `src/network/index.ts` inside query functions.
- Key factories follow TkDodo pattern in `src/reactQuery/keys.tsx`. Always use key factories, never inline key arrays.
- Import response/request types from `./apiTypes` to type hook returns and `queryFn` promises. This file is auto-generated via `make update-api-types`, do not edit. If a matching type is not found in `apiTypes.ts`, flag it to the developer rather than defining types inline.
