# Changelog

## [1.3.1](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v1.3.0...v1.3.1) (2026-12-02)


### Bug Fixes

* **templates:** render lint-clean code and make auto-format work in tool installs ([b5b56c3](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/b5b56c36f02a46eb611aa9370db370f8c4d5f36c))

## [1.3.0](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v1.2.1...v1.3.0) (2026-11-25)


### Features

* **gda:** add async psycopg driven adapter type ([2f468b8](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/2f468b80d7cb2feef8b6135ea3574c6694262f9f))

## [1.2.1](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v1.2.0...v1.2.1) (2026-11-25)


### Documentation

* add the code of conduct and the security policy ([#42](https://github.com/bancolombia/scaffold-clean-architecture-py/issues/42)) ([f4befa7](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/f4befa78ed6269cb395eb5b1b9b9493bce73582c))

## [1.2.0](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v1.1.0...v1.2.0) (2026-11-24)


### Features

* **gda:** add async SQLAlchemy driven adapter type ([cbf550b](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/cbf550bc5244218fbfef171e9158787414c4fe43))

## [1.1.0](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v1.0.1...v1.1.0) (2026-11-23)


### Features

* **up:** upgrade framework for legacy dependency-injector to wireup ([2098bb2](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/2098bb2193355f2ac252005fe3fde1b0bb40ddd3))

## [1.0.1](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v1.0.0...v1.0.1) (2026-11-19)


### Bug Fixes

* **cli:** state that wireup projects start at 1.0.0 in legacy guard ([3766218](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/376621817ef451186409aa2cb023bc3b65d4585b))

## [1.0.0](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.5.0...v1.0.0) (2026-11-18)


### ⚠ BREAKING CHANGES

* **scaffold:** gep --type agent now generates infrastructure/entry_points/a2a_server instead of agent/, uses server.py, and no longer accepts --enable-kafka or --enable-mcp-client.

### Features

* **scaffold:** wireup DI for new projects ([bdbc252](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/bdbc2524e83c7bb5643d565cffbc3f3bf954d80f))

## [0.5.0](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.4.0...v0.5.0) (2026-10-27)


### Features

* **mcp:** generate health check route for MCP entry points ([70a2645](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/70a2645e63957d211761e7535edc675685031d57))

## [0.4.0](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.3.0...v0.4.0) (2026-10-26)


### Features

* **usecase:** standardize generated use-case module names ([74a19b2](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/74a19b20a448aff780e6439b2814541480ba1111))

## [0.3.0](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.2.1...v0.3.0) (2026-10-26)


### Features

* **model:** generate domain gateways alongside models ([df23f44](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/df23f4400ae53dbb8070379609d5eeba2399e016))

## [0.2.1](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.2.0...v0.2.1) (2026-10-23)


### Bug Fixes

* **refactor:** simplify scaffolder internals and improve extensibility ([8cb0a96](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/8cb0a967d8e00dc5f995e8178d537a3fe5bb7865))

## [0.2.0](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.1.4...v0.2.0) (2026-10-19)


### Features

* **mcp:** add incremental tool support via `--add-tool` flag ([0e919f6](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/0e919f65a4805ed1ec348ef3a4efe1ed834a5c6d))

## [0.1.4](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.1.3...v0.1.4) (2026-09-21)


### Bug Fixes

* **scaffold:** resolve template generation bugs ([8cd012a](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/8cd012a18eeb2b472875e545dbdbd42b087b13b1))

## [0.1.3](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.1.2...v0.1.3) (2026-09-17)


### Documentation

* clean up SDD specification audit artifacts ([1a0374e](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/1a0374e5895864718b9c6ee7b0990023942441fa))

## [0.1.2](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.1.1...v0.1.2) (2026-09-16)


### Documentation

* Update README with uvx command usage ([6b417b5](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/6b417b5a127336140a46b8cd0eae43b2a3d55278))

## [0.1.1](https://github.com/bancolombia/scaffold-clean-architecture-py/compare/v0.1.0...v0.1.1) (2026-05-11)


### Bug Fixes

* simplify PyPI publish command by removing explicit publish URL ([dd42379](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/dd423799c2a35cea3ddf295ad8ec2cecade03237))

## 0.1.0 (2026-05-11)


### Features

* add pre-commit configuration for code quality checks ([adfedd1](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/adfedd1ed5bbe8ea7c2cc890539bf369a39e9ec7))
* added minimal workflows ([8fcf57c](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/8fcf57ceb33d1eadc788bc32f285804f5803018f))
* added seed requirement files ([32411e6](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/32411e6c1db01c09077cae21b96eac29726add16))
* code seed ([57c6f49](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/57c6f4947858317ebac80ccb93fb2b0345c7889d))
* initial project setup for scaffold-ca-python ([4dd60cb](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/4dd60cbfae72d047792cf4a396752d31042cb0e1))
* Initialize scaffold-ca-python with CLI Implementation and CI/CD Infrastructure ([3b4ac25](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/3b4ac259b31e9cfab01012dbda53fcea2a23b32d))
* Initialize scaffold-ca-python with CLI Implementation and CI/CD Infrastructure ([3b4ac25](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/3b4ac259b31e9cfab01012dbda53fcea2a23b32d))
* update functionalities, add GitHub Actions workflows for publishing and release management ([be05722](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/be057226dfee5cfb2233e8280292b91df472de1d))


### Bug Fixes

* Actions and seed code ([f7415f3](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/f7415f36044869d52daf6aa9fd02161f840705a8))
* Actions and seed code ([f7415f3](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/f7415f36044869d52daf6aa9fd02161f840705a8))
* add .python-version file ([ce8b562](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/ce8b5622baed00f2341a582c7ec600beb5aceca4))
* add permission ([2361e52](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/2361e52ec8c2344436bfb963c3969efc602f1834))
* add read permission to build action ([7d4cc6f](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/7d4cc6f101a8f7d27a2b68359fde91d13fdd5412))
* add setup.py ([2935e67](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/2935e67e42b33d454b4a3c1be7e80a23e719a479))
* added ref to token ([26b28e6](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/26b28e64df462b022157a7fbf6eb1fa62c404eee))
* adjusted main branch name ([56d7cfd](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/56d7cfd3e7f87e99fd1f548baa1b8b52d8936d32))
* change license to MIT, update package name in release-please and refactor functions ([8659bff](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/8659bffb579ca2e23ea819e0d18d794b074829a8))
* comment task ([b4aba8f](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/b4aba8f6e7ee8162e6d28a8dc89c37f8c1422c4c))
* configure app_id and priv_key ([6fe283f](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/6fe283f0f6ce880cf52b5157a9e17000e0310370))
* configure app_id and priv_key ([09402c0](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/09402c0480e46ed6689433997802fa5b3fc5c28d))
* module name ([0f63a57](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/0f63a57778ce5de7eb832bed68f5e9f4381dc993))
* remove unnecesary step ([be606eb](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/be606ebc84e46e41012e5acac38f387d0ac1bcc9))
* rename project-name field ([b41c663](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/b41c66304f2fab14f68a4d7df0b1cb48435b2389))
* update publish step to deploy to PyPI instead of TestPyPI ([7920eda](https://github.com/bancolombia/scaffold-clean-architecture-py/commit/7920eda37efaa9d116040122aecacfca321e8253))
