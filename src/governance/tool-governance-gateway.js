import { GovernanceDeniedError } from "../errors.js";
export class ToolGovernanceGateway {
  constructor({ ipl, auditSink }) {
    this.ipl = ipl;
    this.auditSink = auditSink;
  }
  async execute({ operation, context, action, validateResponse }) {
    const decision = this.ipl.evaluate({ operation, context });
    const transaction = context.transaction;
    await this.auditSink.write({
      eventType: "TOOL_GATEWAY_DECISION", outcome: decision.outcome,
      transactionId: transaction && transaction.id,
      providerKey: transaction && transaction.providerKey,
      organizationId: transaction && transaction.expectedOrganizationId,
      tenantId: transaction && transaction.expectedTenantId,
      operation, metadata: { policyId: decision.policyId }
    });
    if (decision.outcome !== "ALLOW") throw new GovernanceDeniedError();
    try {
      const result = await action();
      const validated = await validateResponse(result, context);
      await this.auditSink.write({
        eventType: "TOOL_GATEWAY_RESULT", outcome: "VALIDATED",
        transactionId: transaction.id, providerKey: transaction.providerKey,
        organizationId: transaction.expectedOrganizationId,
        tenantId: transaction.expectedTenantId, operation,
        metadata: { policyId: decision.policyId }
      });
      return validated;
    } catch (error) {
      await this.auditSink.write({
        eventType: "TOOL_GATEWAY_RESULT", outcome: "REJECTED_OR_FAILED",
        transactionId: transaction.id, providerKey: transaction.providerKey,
        organizationId: transaction.expectedOrganizationId,
        tenantId: transaction.expectedTenantId, operation,
        metadata: { policyId: decision.policyId, errorCode: error.code || "EXTERNAL_OPERATION_FAILED" }
      });
      throw error;
    }
  }
}
