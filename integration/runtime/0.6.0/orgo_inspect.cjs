// Read-only database inspection executed inside the already running Orgo API container.
const {PrismaClient}=require('@prisma/client');
const db=new PrismaClient();
(async()=>{try{
 const data=await db.$transaction(async(tx)=>{
  await tx.$executeRawUnsafe('SET TRANSACTION READ ONLY');
  const organizations=await tx.organization.findMany({select:{id:true,slug:true,status:true},orderBy:{slug:'asc'}});
  return {organizations};
 });
 console.log('KSM_JSON '+JSON.stringify(data));
} finally {await db.$disconnect()}})().catch(e=>{console.error(e.message);process.exitCode=1});
