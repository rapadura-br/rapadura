import { faker } from '@faker-js/faker/locale/pt_BR';

export type ReviewerInput = {
  name: string;
  email: string;
  password: string;
};

/**
 * Reviewer accounts are created only by the `create-reviewer` CLI (AD-22, no sign-up route).
 * This factory produces its input; the CLI hook itself is B-3 (E03).
 */
export const reviewerFactory = (overrides: Partial<ReviewerInput> = {}): ReviewerInput => ({
  name: faker.person.fullName(),
  email: faker.internet.email({ provider: 'example.test' }).toLowerCase(),
  password: faker.internet.password({ length: 24 }),
  ...overrides,
});
