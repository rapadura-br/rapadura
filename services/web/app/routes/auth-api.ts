import type { ActionFunctionArgs, LoaderFunctionArgs } from 'react-router';
import { getServices } from '../server/context.ts';

const handle = ({ context, request }: LoaderFunctionArgs | ActionFunctionArgs) =>
  getServices(context).gateway.handle(request);

export const loader = handle;
export const action = handle;
