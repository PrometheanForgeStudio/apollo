// Run by gltf_validator_setup.validate: node gltf_validate.cjs <validator folder> <model>
const fs = require("fs")
const validator = require(process.argv[2])

validator
  .validateBytes(new Uint8Array(fs.readFileSync(process.argv[3])), {
    maxIssues: 200,
  })
  .then(
    (report) => process.stdout.write(JSON.stringify(report)),
    (error) => {
      process.stderr.write(String(error))
      process.exit(1)
    }
  )
